import UIKit

/// Переход между экранами «Связи»: чат над списком, карточка человека, группы или звонка — над чатом или списком. Лист, то, что
/// под ним, и клавиатура едут на пружине приложения.
///
/// Страница пишет в матрицу слоя, сколько ему ехать и как быстро он уже едет, — в ячейки, от которых плоская картинка не
/// меняется. Подпись приходит с её кадром, и тем же кадром на слой ложится движение: дальше его ведёт система, и занятая
/// страница ему не помеха. Под пальцем слои переставляет сама страница. Подписаны слои всегда: появление подписи стоит странице
/// полутора кадров, а новые числа в ней — ничего.
///
/// Клавиатура едет вбок вместе с чатом и исчезает уже за краем, как во всех системных приложениях. Окно у неё чужое, поэтому
/// двигаем не окно, а слои внутри него; не нашлось — страница узнаёт об этом по тому, что клавиатура спряталась.
final class Passage {
    enum Pull: Int {
        /// Слой в руке; нажали; отпустил палец; перехода нет.
        case hand, press, loose, rest
        var calm: Double { self == .loose ? 0.85 : 1 }
    }

    /// `matrix3d(1,0,0,0, 0,1,0,0, .008 лист или .009 остальные + ход ÷ 10⁴ + номер перехода ÷ 10⁵,куда ÷ 10⁶,1 + скорость ÷ 10³,0, 0,0,откуда ÷ 10⁶,1)`
    struct Sign: Equatable {
        let isChat: Bool, pull: Pull, turn: Int
        /// Откуда и куда — от места, на котором слой стоит у страницы.
        let from: Double, to: Double
        /// Как быстро остаток пути уже меняется: в его долях за секунду.
        let speed: Double
        var isRiding: Bool { pull == .press || pull == .loose }

        init?(_ matrix: CATransform3D) {
            let mark = matrix.m31 * 100_000, code = mark.rounded()
            guard (800..<1000).contains(code), abs(mark - code) < 0.01, let pull = Pull(rawValue: Int(code) / 10 % 10) else { return nil }
            isChat = code < 900
            self.pull = pull
            turn = Int(code) % 10
            from = matrix.m43 * 1_000_000
            to = matrix.m32 * 1_000_000
            speed = (matrix.m33 - 1) * 1000
        }
    }

    /// Дорога через равные отрезки времени: какая доля пути осталась.
    struct Way {
        static let step = 1.0 / 120
        let start: Double, from: Double, to: Double, marks: [Double]
        var length: Double { Double(marks.count - 1) * Self.step }
        var places: [Double] { marks.map { to + (from - to) * $0 } }

        func place(at time: Double) -> Double {
            let t = max(0, time - start) / Self.step, i = min(Int(t), marks.count - 1), next = min(i + 1, marks.count - 1)
            return to + (from - to) * (marks[i] + (marks[next] - marks[i]) * min(1, t - Double(i)))
        }

        /// Пружина системы. За место она не заходит: край чата не отрывается от края экрана.
        static func spring(_ pull: Pull, speed: Double) -> [Double] {
            let pace = 20.94, tick = step / 4
            var marks = [1.0], left = 1.0, speed = speed
            while marks.count < 240 {
                for _ in 0..<4 {
                    speed -= (pace * pace * left + 2 * pull.calm * pace * speed) * tick
                    left += speed * tick
                }
                if left <= 0 || left < 0.001 && abs(speed) < 0.03 { break }
                marks.append(left)
            }
            return marks + [0]
        }

        /// Поймали на ходу: страница поставила слой туда, где он был кадр назад, — остаток сводим незаметно.
        static let caught = (0...14).map { pow(1 - Double($0) / 14, 3) }
    }

    private struct Rider {
        weak var layer: CALayer?
        let watch: NSKeyValueObservation
        var sign: Sign, place: Double
        var way: Way?
        /// Какими были края чата, пока он не стал листом.
        var edges: (corner: Double, isCut: Bool)?
        /// Ждёт листа, чтобы тронуться вместе с ним: откуда поедет.
        var late: Double?
        func seen(at time: Double) -> Double { place + (way?.place(at: time) ?? 0) }
    }

    private static let key = "passage", shown = "passage.shown"
    private let page: CALayer
    /// Углы экрана: на ходу чат — лист с такими же.
    private let corner: Double
    /// Подписанных слоёв на странице не нашлось.
    private let missed: () -> Void
    private var riders: [ObjectIdentifier: Rider] = [:]
    private weak var keyboard: CALayer?
    private var isAway = false
    private var turn = 0
    /// Сколько раз подряд слоёв не нашлось. Один раз — не повод: телефон могли заблокировать, едва нажав на чат.
    private var misses = 0
    /// До какой секунды искать слои.
    private var deadline = 0.0
    private let probe = Probe()

    init(page: CALayer, corner: Double = 0, missed: @escaping () -> Void = {}) {
        self.page = page
        self.corner = corner
        self.missed = missed
        page.addSublayer(probe.layer)
        probe.told = { [weak self] in _ = self?.look() }
        // Следующая клавиатура встаёт на своё место, даже если прежняя ушла за край и ещё не доложила, что спряталась.
        for name in [UIResponder.keyboardWillShowNotification, UIResponder.keyboardDidHideNotification] {
            NotificationCenter.default.addObserver(self, selector: #selector(comeBack), name: name, object: nil)
        }
    }

    /// Переход начался, подписанные слои придут с кадром страницы: ищем их перед отправкой, чтобы тронуться тем же кадром.
    func begin(turn: Int, carrying keyboard: CALayer? = nil) {
        self.turn = turn
        self.keyboard = keyboard
        // Без клавиатуры — прежняя, может быть, ещё за краем: своё место она займёт, когда спрячется.
        if keyboard != nil { isAway = false }
        let isLooking = deadline > 0
        deadline = CACurrentMediaTime() + 1
        guard !isLooking else { return }
        FrameEnd.listen(at: FrameEnd.commit - 1) { [weak self] in self?.look() ?? true }
    }

    /// Переход кончился. Чат ушёл с клавиатурой — она за краем и прячется незаметно.
    func end(hiding view: UIView? = nil) {
        deadline = 0
        riders = riders.filter { $0.value.layer != nil }
        guard let keyboard else { return }
        self.keyboard = nil
        keyboard.removeAnimation(forKey: Self.key)
        put(keyboard, view.map { Double($0.bounds.width) } ?? 0)
        guard let view else { return }
        isAway = true
        gone = keyboard
        UIView.performWithoutAnimation { _ = view.endEditing(true) }
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.5) { [weak self] in self?.comeBack() }
    }

    /// Страница начала сначала.
    func drop() {
        deadline = 0
        riders.keys.forEach(part)
        keyboard = nil
        comeBack()
    }

    /// Искать ли дальше: слои одного перехода приходят одним кадром.
    func look() -> Bool {
        guard deadline > 0 else { return true }
        find(page)
        // Чат под карточкой сам был листом и хранит номер своего перехода: через десять номера повторяются.
        let isFound = riders.values.contains { $0.sign.turn == turn && $0.sign.isChat && $0.sign.pull != .rest && $0.layer != nil }
        guard isFound || CACurrentMediaTime() > deadline else { return false }
        deadline = 0
        misses = isFound ? 0 : misses + 1
        if !isFound { riders.keys.forEach { riders[$0]?.late = nil } }
        if misses > 1 { missed() }
        return true
    }

    private func find(_ layer: CALayer) {
        let id = ObjectIdentifier(layer)
        if riders[id]?.layer == nil, let sign = Sign(layer.transform), sign.turn == turn {
            let watch = layer.observe(\.transform) { [weak self] _, _ in MainActor.assumeIsolated { self?.changed(id) } }
            riders[id] = Rider(layer: layer, watch: watch, sign: sign, place: layer.transform.m41)
            round(id)
            sign.isRiding ? start(id, from: sign.from) : ride(id, nil)
        }
        layer.sublayers?.forEach(find)
    }

    /// Трогаются все одним кадром. Под новым чатом слои давно известны, а сам он приходит тем же кадром страницы, но найти его
    /// ещё надо: без него они поехали бы первыми, и у края экрана открылась бы щель.
    private func start(_ id: ObjectIdentifier, from: Double) {
        riders[id]?.late = from
        guard riders.values.contains(where: { $0.layer != nil && $0.sign.turn == turn && $0.sign.isChat && $0.sign.isRiding }) else {
            return probe.setNeedsLayout()
        }
        let now = CACurrentMediaTime()
        for (id, rider) in riders {
            guard let from = rider.late else { continue }
            ride(id, Way(start: now, from: from, to: rider.sign.to, marks: Way.spring(rider.sign.pull, speed: rider.sign.speed)))
        }
    }

    /// Страница переставила слой или сменила подпись.
    private func changed(_ id: ObjectIdentifier) {
        guard let rider = riders[id], let matrix = rider.layer?.transform else { return }
        guard let sign = Sign(matrix) else { return part(id) }
        guard sign != rider.sign || matrix.m41 != rider.place else { return }
        let now = CACurrentMediaTime(), left = rider.seen(at: now) - matrix.m41
        riders[id]?.sign = sign
        riders[id]?.place = matrix.m41
        guard sign != rider.sign else { return carry(id) }
        round(id)
        switch sign.pull {
        case .rest:
            ride(id, nil)
            rider.layer?.removeAnimation(forKey: Self.shown)
        case .hand: ride(id, rider.way == nil || abs(left) < 0.5 ? nil : Way(start: now, from: left, to: 0, marks: Way.caught))
        // Уже ехал — едет дальше оттуда, где его видно, а не оттуда, где он по расчёту страницы.
        default: start(id, from: rider.way == nil ? sign.from : left)
        }
    }

    /// Подписи нет — слой стоит там, где его поставила страница.
    private func part(_ id: ObjectIdentifier) {
        guard let rider = riders.removeValue(forKey: id) else { return }
        for key in [Self.key, Self.shown] { rider.layer?.removeAnimation(forKey: key) }
        if let layer = rider.layer, let edges = rider.edges { cut(layer, edges.corner, edges.isCut) }
        guard rider.sign.isChat, let keyboard else { return }
        keyboard.removeAnimation(forKey: Self.key)
        put(keyboard, 0)
    }

    private func round(_ id: ObjectIdentifier) {
        guard let rider = riders[id], let layer = rider.layer, rider.sign.isChat, (rider.sign.pull == .rest) == (rider.edges != nil) else { return }
        if let edges = rider.edges {
            riders[id]?.edges = nil
            cut(layer, edges.corner, edges.isCut)
        } else {
            riders[id]?.edges = (layer.cornerRadius, layer.masksToBounds)
            layer.cornerCurve = .continuous
            cut(layer, corner, true)
        }
    }

    private func cut(_ layer: CALayer, _ corner: Double, _ isCut: Bool) {
        layer.cornerRadius = corner
        layer.masksToBounds = isCut
    }

    private func ride(_ id: ObjectIdentifier, _ way: Way?) {
        riders[id]?.way = way
        riders[id]?.late = nil
        guard let rider = riders[id], let layer = rider.layer else { return }
        layer.removeAnimation(forKey: Self.key)
        if rider.sign.isChat { keyboard?.removeAnimation(forKey: Self.key) }
        carry(id)
        guard let way else { return }
        layer.add(animation("position.x", way, way.places), forKey: Self.key)
        if way.to == 0, way.from > 0 { show(layer) }
        guard rider.sign.isChat else { return }
        keyboard?.add(animation("sublayerTransform", way, way.places.map { NSValue(caTransform3D: CATransform3DMakeTranslation($0, 0, 0)) }),
                      forKey: Self.key)
    }

    /// Новый слой приходит раньше, чем его удаётся найти. Чтобы чат не мелькнул на месте, страница ставит его невидимым, а
    /// виден он с первого же движения. Прозрачность слоя здесь не спрашиваем: у знакомого она меняется позже подписи.
    private func show(_ layer: CALayer) {
        let show = CABasicAnimation(keyPath: "opacity")
        show.fromValue = 1
        show.toValue = 1
        show.fillMode = .forwards
        show.isRemovedOnCompletion = false
        layer.add(show, forKey: Self.shown)
    }

    private func animation(_ path: String, _ way: Way, _ values: [Any]) -> CAAnimation {
        let ride = CAKeyframeAnimation(keyPath: path)
        ride.values = values
        ride.isAdditive = true
        ride.duration = way.length
        // Слой, который уехал, страница уберёт чуть позже: до тех пор он ждёт за краем.
        ride.fillMode = .forwards
        ride.isRemovedOnCompletion = way.to == 0
        ride.preferredFrameRateRange = CAFrameRateRange(minimum: 80, maximum: 120, preferred: 120)
        return ride
    }

    /// Клавиатура стоит там же, где чат.
    private func carry(_ id: ObjectIdentifier) {
        guard let rider = riders[id], rider.sign.isChat, let keyboard else { return }
        put(keyboard, rider.place)
    }

    private weak var gone: CALayer?

    @objc private func comeBack() {
        guard isAway else { return }
        isAway = false
        if let gone { put(gone, 0) }
    }

    private func put(_ layer: CALayer, _ x: Double) {
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        layer.sublayerTransform = x == 0 ? CATransform3DIdentity : CATransform3DMakeTranslation(x, 0, 0)
        CATransaction.commit()
    }

    /// В списке окон клавиатуры нет: знает о ней только сцена. Спрашивать сам класс окна нельзя — на iOS 27 это роняет приложение.
    static func keyboard(in scene: UIWindowScene?) -> UIWindow? {
        ["keyboardSceneDelegate", "keyboardWindow"].reduce(scene as NSObject?) { owner, name in
            let name = NSSelectorFromString(name)
            guard let owner, owner.responds(to: name) else { return nil }
            return owner.perform(name)?.takeUnretainedValue() as? NSObject
        } as? UIWindow
    }
}
