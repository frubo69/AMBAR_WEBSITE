import UIKit

/// Что останется от записи: края двигают, меньше наименьшего не сжать.
nonisolated struct Trim: Equatable {
    enum Edge { case from, to }
    let length: Double, least: Double
    private(set) var part: ClosedRange<Double>

    init(length: Double, least: Double) {
        self.length = length
        self.least = min(length, least)
        part = 0...max(0, length)
    }

    var isWhole: Bool { part.lowerBound <= 0 && part.upperBound >= length }

    mutating func move(_ edge: Edge, to time: Double) {
        switch edge {
        case .from: part = max(0, min(time, part.upperBound - least))...part.upperBound
        case .to: part = part.lowerBound...min(length, max(time, part.lowerBound + least))
        }
    }

    func clamp(_ time: Double) -> Double { min(part.upperBound, max(part.lowerBound, time)) }
}

/// Полоса прослушивания: столбики голоса или кадры ролика, края для обрезки, посередине — «слушать» и время.
final class Cut: UIView, UIGestureRecognizerDelegate {
    /// Ширина края: за него берутся пальцем.
    static let knob = 16.0
    private(set) var trim = Trim(length: 0, least: 1)
    /// Двигают край или место: где сейчас, отпустили ли.
    var onTrim: (_ edge: Trim.Edge, _ isDone: Bool) -> Void = { _, _ in }
    var onSeek: (_ time: Double, _ isDone: Bool) -> Void = { _, _ in }
    var onPlay: () -> Void = {}
    var onFeel: (Feel) -> Void = { _ in }

    private let fill = UIView()
    private let rest = UIView(), wait = UIView(), done = UIView()
    private let still = CAShapeLayer(), ahead = CAShapeLayer(), past = CAShapeLayer()
    private let frames = UIView(), veilLeft = UIView(), veilRight = UIView()
    private let gripLeft = UIView(), gripRight = UIView()
    private let pill = UIView(), icon = UIImageView(), time = UILabel()
    private var bars: [Double] = [], hasFrames = false, now = 0.0
    private enum Grab { case edge(Trim.Edge), seek }
    private var grab: Grab?
    private var down = 0.0, grabbed = 0.0

    init() {
        super.init(frame: .zero)
        for (box, line) in [(rest, still), (wait, ahead), (done, past)] {
            box.clipsToBounds = true
            box.isUserInteractionEnabled = false
            line.lineCap = .round
            line.lineWidth = 2
            box.layer.addSublayer(line)
        }
        frames.clipsToBounds = true
        frames.isUserInteractionEnabled = false
        for veil in [veilLeft, veilRight] { veil.backgroundColor = UIColor(white: 0, alpha: 0.5) }
        fill.isUserInteractionEnabled = false
        for grip in [gripLeft, gripRight] {
            grip.backgroundColor = .white
            grip.layer.cornerRadius = 1.5
            grip.isUserInteractionEnabled = false
        }
        icon.tintColor = .white
        icon.contentMode = .center
        time.font = .monospacedDigitSystemFont(ofSize: 13, weight: .semibold)
        time.textColor = .white
        time.textAlignment = .right
        pill.layer.cornerRadius = 11
        pill.addSubview(icon)
        pill.addSubview(time)
        pill.isAccessibilityElement = true
        pill.accessibilityTraits = [.button, .startsMediaSession]
        [rest, frames, veilLeft, veilRight, fill, wait, done, gripLeft, gripRight, pill].forEach(addSubview)
        addGestureRecognizer(UITapGestureRecognizer(target: self, action: #selector(tapped)))
        let pan = UIPanGestureRecognizer(target: self, action: #selector(dragged))
        pan.maximumNumberOfTouches = 1
        pan.delegate = self
        addGestureRecognizer(pan)
        icon.image = Self.play
    }

    required init?(coder: NSCoder) { nil }

    private static let look = UIImage.SymbolConfiguration(pointSize: 11, weight: .bold)
    private static let play = UIImage(systemName: "play.fill", withConfiguration: look), pause = UIImage(systemName: "pause.fill", withConfiguration: look)

    /// Столбиков нет — это кружок: у него кадры, а слушают его в самом круге.
    private var isRound: Bool { bars.isEmpty }
    /// Кадры квадратные: сколько их поместится.
    var tiles: Int { max(1, Int((bounds.width / max(1, bounds.height)).rounded(.up))) }

    func open(length: Double, bars: [Double], accent: UIColor, isDay: Bool) {
        settle(length: length, bars: bars)
        hasFrames = false
        frames.isHidden = true
        now = 0
        fill.backgroundColor = accent
        pill.backgroundColor = accent.mixed(.white, 0.1)
        still.strokeColor = (isDay ? UIColor.black : .white).withAlphaComponent(0.4).cgColor
        ahead.strokeColor = UIColor(white: 1, alpha: 0.5).cgColor
        past.strokeColor = UIColor.white.cgColor
        lay()
        show(time: 0, isPlaying: false)
    }

    func settle(length: Double, bars: [Double]) {
        trim = Trim(length: length, least: max(1, 56 * length / max(1, bounds.width)))
        self.bars = bars
        draw()
        lay()
    }

    /// Кадры ролика вместо столбиков.
    func show(_ pictures: [CGImage]) {
        if !hasFrames { frames.layer.fade(1, 0.2, from: 0) }
        hasFrames = !pictures.isEmpty
        frames.isHidden = !hasFrames
        frames.layer.sublayers?.forEach { $0.removeFromSuperlayer() }
        let high = bounds.height
        for (at, picture) in pictures.enumerated() {
            let tile = CALayer()
            tile.contents = picture
            tile.contentsGravity = .resizeAspectFill
            tile.masksToBounds = true
            tile.frame = CGRect(x: Double(at) * high, y: 0, width: high, height: high)
            frames.layer.addSublayer(tile)
        }
        [still, ahead, past].forEach { $0.isHidden = hasFrames }
        lay()
    }

    private var canTrim: Bool { trim.length >= 2 }

    func x(_ time: Double) -> Double {
        let edge = Self.knob
        return edge + (bounds.width - 2 * edge) * (trim.length > 0 ? time / trim.length : 0)
    }

    private func time(_ x: Double) -> Double {
        let edge = Self.knob
        return max(0, min(trim.length, (x - edge) / max(1, bounds.width - 2 * edge) * trim.length))
    }

    /// Столбики — точки, вытянутые вверх и вниз от середины.
    private func draw() {
        let path = CGMutablePath(), middle = bounds.height / 2, step = Cut.pitch
        for (at, bar) in bars.enumerated() {
            let x = 21 + Double(at) * step, high = max(0.01, bar * 13 - 2) / 2
            path.move(to: CGPoint(x: x, y: middle - high))
            path.addLine(to: CGPoint(x: x, y: middle + high))
        }
        [still, ahead, past].forEach { $0.path = path }
    }

    static let pitch = 3.0
    /// Сколько столбиков поместится.
    static func count(_ width: Double) -> Int { max(8, Int((width - 42) / pitch) + 1) }

    private func lay() {
        let high = bounds.height, left = x(trim.part.lowerBound) - Self.knob, right = x(trim.part.upperBound) + Self.knob
        fill.frame = CGRect(x: left, y: 0, width: right - left, height: high)
        fill.layer.cornerRadius = high / 2
        fill.layer.cornerCurve = .continuous
        rest.frame = bounds
        let inner = CGRect(x: left + Self.knob, y: 0, width: right - left - 2 * Self.knob, height: high)
        wait.frame = inner.insetBy(dx: -2, dy: 0)
        ahead.frame.origin = CGPoint(x: -wait.frame.minX, y: 0)
        frames.frame = bounds
        frames.layer.cornerRadius = high / 2
        veilLeft.frame = CGRect(x: 0, y: 0, width: max(0, left + 8), height: high)
        veilRight.frame = CGRect(x: right - 8, y: 0, width: max(0, bounds.width - right + 8), height: high)
        for veil in [veilLeft, veilRight] {
            veil.isHidden = !hasFrames
            veil.layer.cornerRadius = high / 2
        }
        if hasFrames { hole(inner) } else { fill.layer.mask = nil }
        gripLeft.frame = CGRect(x: left + 10, y: high / 2 - 6, width: 3, height: 12)
        gripRight.frame = CGRect(x: right - 13, y: high / 2 - 6, width: 3, height: 12)
        for grip in [gripLeft, gripRight] { grip.isHidden = !canTrim }
        pill.isHidden = isRound
        let isNarrow = inner.width < 70
        let wide = isNarrow ? 27.0 : 63
        pill.frame = CGRect(x: inner.midX - wide / 2, y: high / 2 - 11, width: wide, height: 22)
        icon.frame = CGRect(x: 3, y: 0.5, width: 21, height: 21)
        time.frame = CGRect(x: 20, y: 0, width: 36, height: 22)
        time.alpha = isNarrow ? 0 : 1
        mark()
    }

    /// У ролика края цветные, а середина — сами кадры.
    private func hole(_ inner: CGRect) {
        let mask = fill.layer.mask as? CAShapeLayer ?? CAShapeLayer(), path = UIBezierPath(rect: fill.bounds)
        path.append(UIBezierPath(rect: CGRect(x: inner.minX - fill.frame.minX, y: 0, width: inner.width, height: inner.height)))
        mask.fillRule = .evenOdd
        mask.path = path.cgPath
        fill.layer.mask = mask
    }

    private func mark() {
        let inner = wait.frame, to = max(inner.minX, min(inner.maxX, x(now)))
        done.frame = CGRect(x: inner.minX, y: 0, width: now > trim.part.lowerBound ? to - inner.minX : 0, height: bounds.height)
        past.frame.origin = CGPoint(x: -inner.minX, y: 0)
    }

    func show(time now: Double, isPlaying: Bool) {
        self.now = now
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        mark()
        CATransaction.commit()
        let isStarted = isPlaying || now > trim.part.lowerBound + 0.01
        let left = isStarted ? now - trim.part.lowerBound : trim.part.upperBound - trim.part.lowerBound
        let seconds = Int(max(0, left).rounded(isStarted ? .down : .toNearestOrAwayFromZero))
        time.text = "\(seconds / 60):" + String(format: "%02d", seconds % 60)
        pill.accessibilityLabel = isPlaying ? "Пауза" : "Слушать"
        let image = isPlaying ? Self.pause : Self.play
        guard icon.image !== image, let image else { return }
        icon.setSymbolImage(image, contentTransition: .replace.offUp)
    }

    // MARK: - пальцы

    @objc private func tapped() { if !isRound { onPlay() } }

    override func gestureRecognizerShouldBegin(_ gesture: UIGestureRecognizer) -> Bool { trim.length > 0 }

    /// Куда лёг палец. Движение узнаётся позже, и быстрый палец к тому времени уже далеко от края, за который взялись.
    func gestureRecognizer(_ gesture: UIGestureRecognizer, shouldReceive touch: UITouch) -> Bool {
        if gesture.numberOfTouches == 0 { down = touch.location(in: self).x }
        return true
    }

    @objc func dragged(_ pan: UIPanGestureRecognizer) {
        let place = pan.location(in: self).x
        switch pan.state {
        case .began:
            let left = x(trim.part.lowerBound) - Self.knob / 2, right = x(trim.part.upperBound) + Self.knob / 2
            if canTrim, min(abs(down - left), abs(down - right)) < 24 {
                let edge: Trim.Edge = abs(down - left) < abs(down - right) ? .from : .to
                grab = .edge(edge)
                grabbed = x(edge == .from ? trim.part.lowerBound : trim.part.upperBound) - down
            } else { grab = .seek }
            onFeel(.selection)
            UIView.animate(withDuration: 0.2) { self.pill.alpha = 0 }
            fallthrough
        case .changed:
            follow(place, isDone: false)
        case .ended, .cancelled, .failed:
            follow(place, isDone: true)
            grab = nil
            UIView.animate(withDuration: 0.3) { self.pill.alpha = 1 }
        default: break
        }
    }

    private func follow(_ place: Double, isDone: Bool) {
        switch grab {
        case .edge(let edge):
            let before = trim
            trim.move(edge, to: time(place + grabbed))
            if trim != before, trim.part.upperBound - trim.part.lowerBound <= trim.least || trim.isWhole { onFeel(.selection) }
            now = trim.part.lowerBound
            CATransaction.begin()
            CATransaction.setDisableActions(true)
            lay()
            CATransaction.commit()
            onTrim(edge, isDone)
        case .seek: onSeek(trim.clamp(time(place)), isDone)
        case nil: break
        }
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        lay()
    }

    override func accessibilityActivate() -> Bool {
        onPlay()
        return true
    }
}

extension UIColor {
    /// Свой цвет, в который подмешали другой.
    func mixed(_ other: UIColor, _ part: Double) -> UIColor {
        var (r, g, b, a): (CGFloat, CGFloat, CGFloat, CGFloat) = (0, 0, 0, 0), (x, y, z, w): (CGFloat, CGFloat, CGFloat, CGFloat) = (0, 0, 0, 0)
        guard getRed(&r, green: &g, blue: &b, alpha: &a), other.getRed(&x, green: &y, blue: &z, alpha: &w) else { return self }
        return UIColor(red: r + (x - r) * part, green: g + (y - g) * part, blue: b + (z - b) * part, alpha: a)
    }
}
