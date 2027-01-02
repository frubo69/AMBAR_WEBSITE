import UIKit

/// Запись видна поверх всего, и клавиатуры тоже: круг заходит на неё. Мимо кнопок касания идут в чат.
final class RecordWindow: UIWindow {
    init(_ stage: UIView, scene: UIWindowScene) {
        super.init(windowScene: scene)
        windowLevel = UIWindow.Level(rawValue: 10_000_010)
        backgroundColor = nil
        let root = UIViewController()
        rootViewController = root
        stage.frame = bounds
        stage.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        root.view.addSubview(stage)
        isHidden = false
    }

    required init?(coder: NSCoder) { nil }

    override func hitTest(_ point: CGPoint, with event: UIEvent?) -> UIView? {
        let view = super.hitTest(point, with: event)
        return view === self || view === rootViewController?.view ? nil : view
    }

    /// Часы и батарею красит экран под нами. Возьмись за них это окно — на светлом чате они мигали бы белым, когда оно уходит.
    @objc func _canAffectStatusBarAppearance() -> Bool { false }
}

/// Всё, что видно, пока идёт запись: полоса, круг, замок, а на паузе — прослушивание.
final class RecordStage: UIView {
    enum Way { case sent, cancelled, deleted, dropped }

    let bar = RecordBar(), latch = Latch(), cut = Cut()
    let orb: Orb
    /// Круг с камерой; у голоса его нет.
    let round: RoundView?
    private(set) var seat: Seat
    private let take: any Take
    let bin: RoundKey, more: RoundKey, send = UIButton(), go = UIButton()
    private var beat: Beat?
    /// Едет вместе с низом чата за клавиатурой.
    private let ground = Ground()
    private(set) var isStill = false
    private var isLeaving = false, isFlying = false
    private var folded = 0.0
    private static let fold = 0.4
    /// Место в ленте, куда летит запись: кнопка «слушать» со своими цветами или сам кружок.
    struct Nest {
        let place: CGRect, paint: UIColor, ink: UIColor
    }
    private var nest: Nest?
    var onSend: () -> Void = {}, onPause: () -> Void = {}, onMore: () -> Void = {}, onBin: () -> Void = {}, onStop: () -> Void = {}
    /// Крестик у ответа.
    var onQuote: () -> Void = {}
    /// Перед каждым кадром.
    var onTick: () -> Void = {}

    init(_ take: any Take, seat: Seat) {
        self.take = take
        self.seat = seat
        orb = Orb(color: seat.accent, isRound: take.isRound)
        round = (take as? RoundTake).map { take in RoundView(eye: take.eye, isDay: seat.isDay) { take.shot() } }
        var bin: () -> Void = {}, more: () -> Void = {}
        self.bin = RoundKey(Mark.bin, side: seat.clip.height, clear: false, label: "Удалить запись") { bin() }
        self.more = RoundKey(take.isRound ? Mark.camera : Mark.mic, side: 40, label: "Записать дальше") { more() }
        super.init(frame: .zero)
        bin = { [weak self] in self?.onBin() }
        more = { [weak self] in self?.onMore() }
        overrideUserInterfaceStyle = seat.isDay ? .light : .dark
        for key in [self.bin, self.more] { key.hide() }
        ground.frame = bounds
        if let round { addSubview(round) }
        addSubview(ground)
        send.setImage(Mark.plane, for: .normal)
        let gloss = Gloss(seat.accent)
        gloss.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        send.insertSubview(gloss, at: 0)
        send.tintColor = .white
        send.accessibilityLabel = "Отправить"
        send.alpha = 0
        cut.alpha = 0
        go.accessibilityLabel = "Отправить"
        [bar, cut, send, self.bin, self.more].forEach(ground.addSubview)
        if let round {
            [round.flip, round.light].forEach(ground.addSubview)
            (take as? RoundTake)?.onSight = { [weak round] in round?.see() }
        }
        [latch, orb, go].forEach(ground.addSubview)
        send.addAction(UIAction { [weak self] _ in self?.onSend() }, for: .touchUpInside)
        go.addAction(UIAction { [weak self] _ in self?.onSend() }, for: .touchUpInside)
        latch.key.addAction(UIAction { [weak self] _ in self?.onPause() }, for: .touchUpInside)
        bar.stop.addAction(UIAction { [weak self] _ in self?.onStop() }, for: .touchUpInside)
        bar.quote.close.addAction(UIAction { [weak self] _ in self?.onQuote() }, for: .touchUpInside)
        go.isHidden = true
    }

    required init?(coder: NSCoder) { nil }

    /// Пустое место касаний не берёт.
    private final class Ground: UIView {
        override func hitTest(_ point: CGPoint, with event: UIEvent?) -> UIView? {
            let view = super.hitTest(point, with: event)
            return view === self ? nil : view
        }
    }

    override func hitTest(_ point: CGPoint, with event: UIEvent?) -> UIView? {
        let view = super.hitTest(point, with: event)
        return view === self ? nil : view
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        guard bar.bounds.size != bounds.size else { return }
        ground.bounds.size = bounds.size
        bar.frame = ground.bounds
        round?.frame = bounds
        place(seat)
    }

    /// Поле у страницы сдвинулось. Убрали ответ — полоса опускается к одной строке, и всё, что стоит на ней, следом.
    func place(_ seat: Seat) {
        if beat != nil, !isLeaving, self.seat.quote != nil, seat.quote == nil { folded = CACurrentMediaTime() + Self.fold }
        guard CACurrentMediaTime() < folded else { return put(seat) }
        UIView.animate(withDuration: Self.fold, delay: 0, usingSpringWithDamping: 1, initialSpringVelocity: 0,
                       options: [.beginFromCurrentState, .allowUserInteraction]) { self.put(seat) }
    }

    private func put(_ seat: Seat) {
        self.seat = seat
        ground.center = CGPoint(x: bounds.midX, y: bounds.midY)
        bar.seat(seat)
        let centre = CGPoint(x: seat.key.midX, y: seat.key.midY), strip = seat.strip, row = seat.row
        orb.center = centre
        go.frame = CGRect(x: centre.x - Orb.core / 2, y: centre.y - Orb.core / 2, width: Orb.core, height: Orb.core)
        latch.center = CGPoint(x: centre.x, y: centre.y - Latch.above)
        bin.center = CGPoint(x: seat.clip.midX, y: seat.clip.midY)
        more.center = CGPoint(x: centre.x, y: strip.minY - 22 - 20)
        send.frame = CGRect(x: strip.maxX - 3 - 40, y: row.minY + 3, width: 40, height: row.height - 6)
        cut.frame = CGRect(x: strip.minX + 3, y: row.minY + 3, width: send.frame.minX - 14 - strip.minX - 3, height: row.height - 8)
        if beat != nil, !isLeaving { bar.span(isStill ? strip : seat.bar) }
        guard let round else { return }
        round.flip.center = CGPoint(x: seat.clip.midX, y: strip.minY - 8 - 20)
        round.light.center = CGPoint(x: seat.clip.midX + 51, y: strip.minY - 8 - 20)
        round.place(top: seat.top, keyboard: seat.keyboard, floor: strip.minY)
    }

    // MARK: - запись

    func appear(isLocked: Bool) {
        layoutIfNeeded()
        bar.appear(isLocked: isLocked)
        orb.appear(isLocked: isLocked)
        latch.appear(isLocked: isLocked, isDay: seat.isDay)
        round?.appear()
        go.isHidden = !isLocked
        run()
    }

    private func run() {
        beat?.stop()
        beat = Beat { [weak self] time in self?.tick(time) }
    }

    private func tick(_ time: Double) {
        guard !isLeaving else { return orb.tick(time) }
        if !isStill {
            let seconds = take.seconds
            bar.tick(seconds)
            round?.tick(seconds)
            orb.hear(take.level)
            orb.tick(time)
            latch.turn(min(1, orb.rise / 105))
        }
        onTick()
    }

    func follow(_ slip: Slip) {
        orb.follow(slip)
        bar.drag(slip.hint)
    }

    func lock() {
        orb.lock()
        latch.shut()
        bar.lock()
        go.isHidden = false
    }

    // MARK: - прослушать

    func still(_ length: Double) {
        isStill = true
        go.isHidden = true
        orb.shrink()
        latch.give()
        bar.empty(isCancelled: false)
        let strip = seat.strip
        UIView.animate(withDuration: 0.35, delay: 0, usingSpringWithDamping: 0.9, initialSpringVelocity: 0) { self.bar.span(strip) }
        cut.open(length: length, bars: take.isRound ? [] : take.bars(Cut.count(cut.bounds.width), nil), accent: seat.accent, isDay: seat.isDay)
        // Кадры ролика ещё не готовы: полоса пока вся из последнего.
        if let last = round?.rest()?.cgImage { cut.show(Array(repeating: last, count: cut.tiles)) }
        cut.alpha = 1
        cut.layer.fade(1, 0.2, from: 0, after: 0.06)
        send.alpha = 1
        send.layer.fade(1, 0.08, from: 0, after: 0.1)
        send.layer.go("transform.scale", 1, Spring(speed: 22, calm: 0.7), from: 0.6, after: 0.1)
        bin.pop(true, after: 0.05)
        more.pop(take.seconds < take.most - 1, after: 0.12)
    }

    /// Запись дописалась: в ней бывает на пару слов больше, чем было при нажатии.
    func settle(_ length: Double) {
        guard isStill, cut.trim.isWhole else { return }
        cut.settle(length: length, bars: take.isRound ? [] : take.bars(Cut.count(cut.bounds.width), nil))
    }

    /// Дальше — снова запись, уже без пальца.
    func resume() {
        isStill = false
        hideStrip()
        bar.appear(isLocked: true, from: seat.strip)
        orb.appear(isLocked: true)
        latch.appear(isLocked: true, isDay: seat.isDay)
        round?.resume()
        go.isHidden = false
    }

    private func hideStrip() {
        cut.alpha = 0
        cut.layer.fade(0, 0.15, from: 1)
        send.alpha = 0
        send.layer.fade(0, 0.12, from: 1)
        for key in [bin, more] { key.pop(false) }
    }

    // MARK: - уход

    /// Где красная точка или корзина: оттуда страница ведёт свою корзину.
    var spot: CGRect {
        let own = isStill ? bin.frame : bar.spot
        return ground.convert(own, to: self)
    }

    /// Откуда летит сообщение. Голос после прослушивания — ниоткуда: он просто выезжает снизу.
    var source: CGRect? { round?.circle ?? (isStill ? nil : ground.convert(orb.disk, to: self)) }

    func leave(_ way: Way) {
        isUserInteractionEnabled = false
        isLeaving = true
        if isStill { if way != .sent { hideStrip() } } else {
            // Отправили голос — круг записи ждёт сообщения: он улетит в него. Кружок улетает сам.
            if way != .sent || round != nil { orb.vanish() }
            latch.vanish()
            bar.empty(isCancelled: way == .cancelled)
        }
        guard way != .sent else {
            // Полоса ждёт, пока страница покажет своё поле и тронет ленту: уйди она раньше, на миг не было бы ни той, ни другой.
            return DispatchQueue.main.asyncAfter(deadline: .now() + 0.25) { [weak self] in MainActor.assumeIsolated { self?.fly() } }
        }
        stop()
        bar.leave()
        round?.vanish()
    }

    private func stop() {
        beat?.stop()
        beat = nil
    }

    /// Сообщение встаёт в ленту: вот его место.
    func land(in nest: Nest?) { self.nest = nest }

    /// Лента тронулась — и запись вместе с ней.
    func fly() {
        guard isLeaving, !isFlying else { return }
        isFlying = true
        stop()
        bar.leave()
        if isStill { hideStrip() }
        if let round { return round.fly(to: nest?.place) }
        if !isStill { orb.fly(to: nest.map { Nest(place: convert($0.place, to: ground), paint: $0.paint, ink: $0.ink) }) }
    }

    /// Клавиатура поехала: низ чата уехал на `way` вверх, и мы с ним.
    func ride(by way: Double, _ rides: [CABasicAnimation]) {
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        ground.center.y -= way
        CATransaction.commit()
        for (at, ride) in rides.enumerated() { ground.layer.add(ride, forKey: "kb-\(at)-\(ride.beginTime)") }
    }
}
