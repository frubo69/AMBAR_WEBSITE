import UIKit

/// Слои страницы, которые едут за клавиатурой.
///
/// Раскладок у чата и у формы две: высокая, когда клавиатуры нет, и короткая, когда она стоит. Дорогу между ними
/// проезжает приложение: кладёт на слои ленты, поля, подвала ту же пружину, что система на клавиатуру, и тем же кадром.
/// Страница могла бы ехать сама, но её кадр всегда приходит следом, и поле отставало бы.
///
/// Какие слои двигать и насколько поднята их раскладка, страница пишет в их матрицу — в ячейки, от которых плоская
/// картинка не меняется. Подпись приходит вместе с раскладкой, одним кадром, поэтому подмены не видно.
///
/// Тем же путём лента поднимается за новым сообщением: оно уже стоит на своём месте, а всю переписку приложение опускает
/// туда, где она была, и везёт обратно. Страница двигала бы каждую строку своим слоем и трогалась бы на несколько кадров позже.
/// И так же раскрывается поле ввода, когда над ним встаёт ответ или в нём прибавилась строка.
final class KeyboardLift {
    /// На сколько точек лента поднялась, какой кривой ехать и который это подъём.
    struct Push: Equatable {
        enum Curve: Int {
            /// Отправили своё; пришло чужое; открылся или закрылся ответ; прибавилась строка.
            case sent, came, fold, line
        }
        let way: Double, curve: Curve, turn: Int

        /// `1 ± ((шестнадцатые доли точки + 1) × 40 + кривая × 10 + номер) ÷ 2²³`: страница хранит числа матрицы с одинарной
        /// точностью, и такое доходит до нас без потерь. Минус — лента опустилась. Ноль — тоже подъём: первое сообщение
        /// в пустом чате летит одно.
        init?(_ cell: Double) {
            let code = Int(((cell - 1) * 0x1p23).rounded()), size = abs(code)
            guard size >= 40, let curve = Curve(rawValue: size / 10 % 4) else { return nil }
            way = Double(size / 40 - 1) / 16 * (code < 0 ? -1 : 1)
            self.curve = curve
            turn = size % 10
        }

        /// С отступа `from` — на своё место.
        func go(_ key: String, _ from: Double) -> CAAnimation {
            switch curve {
            case .sent: return Self.go(key, from, 0.3, Self.rise)
            case .line: return Self.go(key, from, 0.1, CAMediaTimingFunction(name: .easeInEaseOut))
            case .came, .fold:
                let move = Self.spring.move(key, from, 0)
                move.isAdditive = true
                return move
            }
        }

        static let rise = CAMediaTimingFunction(controlPoints: 0.19919, 0.01064, 0.27921, 0.91025)
        static let glide = CAMediaTimingFunction(controlPoints: 0.23, 1, 0.32, 1)
        static let spring = Spring(speed: 23.56, calm: 1)

        /// То же за своё время и своей кривой.
        static func go(_ key: String, _ from: Double, _ time: Double, _ curve: CAMediaTimingFunction) -> CAAnimation {
            let move = CABasicAnimation(keyPath: key)
            move.isAdditive = true
            move.fromValue = from
            move.toValue = 0
            move.duration = time
            move.timingFunction = curve
            move.preferredFrameRateRange = .fast
            return move
        }
    }

    /// Само новое сообщение: на сколько вбок и вниз от своего места в ленте оно начинает и за которым подъёмом едет.
    struct Letter {
        let x: Double, y: Double, turn: Int

        /// `matrix3d(1,0,0,0, 0,1,0,0, .006,вбок ÷ 10⁵,1 + номер ÷ 1000,0, 0,0,вниз ÷ 10⁵,1)`
        init?(_ matrix: CATransform3D) {
            guard abs(matrix.m31 - 0.006) < 0.000_01 else { return nil }
            x = matrix.m32 * 1e5
            y = matrix.m43 * 1e5
            turn = Int(((matrix.m33 - 1) * 1000).rounded())
        }

        /// Своё летит из поля: вбок быстрее, чем вверх. Чужое поднимает лента, а проступает оно той же пружиной, что едет.
        func ride(_ layer: CALayer, _ curve: Push.Curve) {
            guard curve == .sent else { return layer.go("opacity", 1, Push.spring, from: 0) }
            layer.add(Push.go("position.x", x, 0.3, Push.glide), forKey: "letter-x")
            layer.add(Push.go("position.y", y, 0.3, Push.rise), forKey: "letter-y")
        }
    }

    /// Часть поля ввода: его верх уже стоит выше прежнего на `by`, а на экране ему ещё ехать. Или смахнутое сообщение: оно
    /// уже дома, а видно его пока в стороне.
    struct Part {
        enum Role: Int {
            /// Стекло; новая цитата; прежняя; цитата, под которой прибавилась строка.
            case glass, came, gone, same
            /// Сообщение, которое смахнули и отпустили; стрелка ответа за ним.
            case back, cue
            /// Текст в поле.
            case text
        }
        let role: Role, by: Double, turn: Int

        /// `matrix3d(1,0,0,0, 0,1,0,0, .005,что это,1 + номер ÷ 1000,0, 0,0,прирост ÷ 10⁵,1)`
        init?(_ matrix: CATransform3D) {
            guard abs(matrix.m31 - 0.005) < 0.000_01, let role = Role(rawValue: Int(matrix.m32.rounded())) else { return nil }
            self.role = role
            by = matrix.m43 * 1e5
            turn = Int(((matrix.m33 - 1) * 1000).rounded())
        }

        func ride(_ layer: CALayer, _ push: Push) {
            switch role {
            case .glass: return stretch(layer, push)
            case .same: break
            case .text where by > 0:
                // Новая строка поднимается из-за нижнего края текста, а не поверх стекла.
                return layer.add(push.go("contentsRect.origin.y", -by / max(1, layer.bounds.height)), forKey: "fold-\(turn)")
            case .text: break
            case .back, .cue:
                layer.add(push.go("position.x", by), forKey: "back-\(turn)")
                if role == .cue {
                    layer.fade(0, 0.3, from: 1)
                    layer.go("transform.scale", 0.2, Push.spring, from: 1)
                }
                return
            case .came: layer.fade(1, 0.15, from: 0)
            case .gone:
                // Своё место у неё прежнее: уезжает она за краем поля и там остаётся.
                layer.fade(0, 0.2, from: 1)
                let still = CABasicAnimation(keyPath: "position.y")
                still.isAdditive = true
                still.fromValue = -by
                still.toValue = -by
                still.duration = 1
                layer.add(still, forKey: "fold-away")
            }
            layer.add(push.go("position.y", by), forKey: "fold-\(turn)")
        }

        /// Низ стекла стоит, едет верх. Нарисованный край тянется серединой, и скругления остаются скруглениями.
        private func stretch(_ layer: CALayer, _ push: Push) {
            if layer.contents != nil || layer.cornerRadius > 0 {
                layer.contentsCenter = CGRect(x: 0, y: 0.5, width: 1, height: 0.000_1)
                layer.add(push.go("bounds.size.height", -by), forKey: "fold-high-\(turn)")
                layer.add(push.go("position.y", by * (1 - layer.anchorPoint.y)), forKey: "fold-\(turn)")
            }
            layer.sublayers?.forEach { stretch($0, push) }
        }
    }

    private struct Sign: Equatable {
        /// На сколько точек раскладка уже поднята.
        let lifted: Double
        /// Какую часть пути проходит слой.
        let share: Double
        /// Сколько под слоем было без клавиатуры: пока она не выше, он стоит.
        let rest: Double
        let push: Push?

        /// `matrix3d(1,0,0,0, 0,1,0,0, .007,доля,подъём ленты,было ÷ миллион, 0,0,подъём ÷ миллион,1)`. Под открытым фото чат
        /// стоит глубже: матрица умножена на его размер, и первые две ячейки — тоже.
        init?(_ matrix: CATransform3D) {
            guard matrix.m11 > 0, abs(matrix.m31 / matrix.m11 - 0.007) < 0.000_01 else { return nil }
            lifted = matrix.m43 * 1_000_000
            share = matrix.m32 / matrix.m11
            rest = matrix.m34 * 1_000_000
            push = Push(matrix.m33)
        }

        /// Насколько слой выше своего обычного места, когда клавиатура поднялась на `level`.
        func way(_ level: Double) -> Double { max(0, level - rest) * share }
    }

    private struct Rider {
        let layer: CALayer
        /// Пока поверх чата печатают в другом окне, подписи нет, а слой тот же.
        var sign: Sign?
        /// До какой поездки слой уже довезён: каждая кладётся на него один раз. Доехала — система её снимает, и «анимации нет»
        /// не значит «не ехала»: чат ехал бы снова и снова.
        var rode = 0
        let watch: NSKeyValueObservation
    }

    private struct Step {
        let number: Int, from: Double, to: Double, ride: CABasicAnimation
        var key: String { "kb-\(number)" }
        /// Когда добавлен и с какой секунды едет: её назовут, когда кадр уйдёт на экран. Не назвали — дорога всё равно кончается.
        let added = CACurrentMediaTime()
        var start: Double?
        var isOver: Bool { (start ?? added + 0.5) + ride.duration < CACurrentMediaTime() }
    }

    private let page: CALayer
    private var riders: [ObjectIdentifier: Rider] = [:]
    private var steps: [Step] = []
    private var count = 0
    /// Насколько низ чата выше своего обычного места — там, куда он едет.
    private(set) var level = 0.0
    /// Лента поднимается за новым сообщением — вот этим самым кадром.
    var pushed: (Push) -> Void = { _ in }
    /// Слой ленты: он поднимается за сообщениями.
    private var feed: CALayer?
    private var isLooking = false
    private var isWatching = false
    private var isKeeping = false
    private let probe = Probe()

    init(page: CALayer) {
        self.page = page
        page.addSublayer(probe.layer)
    }

    /// Лента открытого чата.
    var list: UIScrollView? { feed.flatMap(Self.list)?.delegate as? UIScrollView }
    /// Остаток дороги — для того, что растёт с места, которое ещё едет.
    var rides: [CABasicAnimation] { steps.filter { !$0.isOver }.compactMap { ride($0, by: $0.to - $0.from) } }

    /// Поднять или опустить низ чата. Без `ride` — встаёт сразу.
    func move(to level: Double, with ride: CABasicAnimation?) {
        steps.removeAll(where: \.isOver)
        if let ride {
            count += 1
            steps.append(Step(number: count, from: self.level, to: level, ride: ride))
            watch()
        } else {
            riders.values.forEach { undress($0.layer) }
            steps = []
        }
        self.level = level
        find()
    }

    /// Клавиатуру тянет палец: низ чата идёт за ним, кадр в кадр.
    func follow(_ level: Double) {
        self.level = level
        for rider in riders.values { if let sign = rider.sign { hold(rider.layer, at: sign.way(sign.lifted) - sign.way(level)) } }
    }

    /// Верх поля ввода, если `list` — лента чата, который едет за клавиатурой.
    func brink(under list: CALayer) -> Double? {
        let signed = riders.values.filter { $0.sign != nil }.map(\.layer)
        guard signed.contains(where: { Self.list(in: $0) === list }) else { return nil }
        func glass(_ layer: CALayer) -> CALayer? {
            Part(layer.transform)?.role == .glass ? layer : layer.sublayers?.lazy.compactMap(glass).first
        }
        return signed.lazy.filter { Self.list(in: $0) == nil }.compactMap(glass).first.map { $0.convert($0.bounds, to: page).minY }
    }

    /// Клавиатура тронулась в эту секунду: слою, который появится по дороге, ехать с неё же. Высоту за один кадр называют и
    /// дважды — тогда вместе с последней поездкой тронулись и все, что ждали этого кадра.
    func started(at time: Double) {
        guard let last = steps.indices.last else { return }
        for index in steps.indices where index == last || steps[index].start == nil { steps[index].start = time }
    }

    func drop() {
        riders.values.forEach { undress($0.layer) }
        riders = [:]
        feed = nil
        steps = []
        level = 0
    }

    /// Обойти слои страницы: какие подписаны сейчас.
    func find() {
        var found: Set<ObjectIdentifier> = []
        func look(_ layer: CALayer) {
            let id = ObjectIdentifier(layer)
            if let sign = Sign(layer.transform) {
                found.insert(id)
                dress(layer, sign)
            } else if riders[id] != nil {
                found.insert(id)
            }
            layer.sublayers?.forEach(look)
        }
        look(page)
        for (id, rider) in riders where !found.contains(id) {
            undress(rider.layer)
            riders[id] = nil
        }
    }

    private func dress(_ layer: CALayer, _ sign: Sign) {
        let id = ObjectIdentifier(layer), before = riders[id]?.sign
        if riders[id] == nil {
            let watch = layer.observe(\.transform) { [weak self] _, _ in MainActor.assumeIsolated { self?.changed(id) } }
            riders[id] = Rider(layer: layer, sign: sign, watch: watch)
        }
        riders[id]?.sign = sign
        hold(layer, at: sign.way(sign.lifted) - sign.way(level))
        let isNew = before?.share != sign.share || before?.rest != sign.rest
        let rode = riders[id]?.rode ?? 0
        for step in steps where isNew || step.number > rode {
            guard !step.isOver, let ride = ride(step, by: sign.way(step.to) - sign.way(step.from)) else { continue }
            layer.add(ride, forKey: step.key)
        }
        riders[id]?.rode = count
    }

    private func ride(_ step: Step, by way: Double) -> CABasicAnimation? {
        guard let ride = step.ride.copy() as? CABasicAnimation else { return nil }
        ride.keyPath = "position.y"
        ride.isAdditive = true
        ride.fromValue = way
        ride.toValue = 0
        ride.beginTime = step.start ?? 0
        ride.fillMode = .backwards
        return ride
    }

    /// Страница переложилась: тем же кадром поправить место.
    private func changed(_ id: ObjectIdentifier) {
        guard let rider = riders[id] else { return }
        let sign = Sign(rider.layer.transform)
        guard rider.sign != sign else { return }
        guard let sign else {
            undress(rider.layer)
            riders[id]?.sign = nil
            return
        }
        if let push = sign.push, push != rider.sign?.push, let list = Self.list(in: rider.layer) {
            // Отправили несколько подряд — подъёмы складываются.
            if push.way != 0 { list.add(push.go("bounds.origin.y", -push.way), forKey: "push-\(push.turn)") }
            pushed(push)
            // Слоя самого сообщения ещё может не быть: страница ставит их один за другим.
            probe.told = { [weak self] in
                self?.probe.told = {}
                Self.deliver(push, in: list)
                self?.unfold(push)
            }
            probe.setNeedsLayout()
        }
        dress(rider.layer, sign)
        lookAgain()
    }

    private static func deliver(_ push: Push, in layer: CALayer) {
        if let letter = Letter(layer.transform), letter.turn == push.turn { letter.ride(layer, push.curve) }
        if let part = Part(layer.transform), part.turn == push.turn { part.ride(layer, push) }
        layer.sublayers?.forEach { deliver(push, in: $0) }
    }

    /// Поле ввода выросло или сложилось: внутри подвала едут его части, а вместе с верхом поля — кнопка «вниз» и затемнение.
    private func unfold(_ push: Push) {
        var by: Double?, still: Set<ObjectIdentifier> = []
        func look(_ layer: CALayer, in rider: CALayer) {
            if let part = Part(layer.transform), part.turn == push.turn {
                part.ride(layer, push)
                by = part.by
                still.insert(ObjectIdentifier(rider))
            }
            layer.sublayers?.forEach { look($0, in: rider) }
        }
        let others = riders.values.map(\.layer).filter { $0 !== feed }
        for rider in others { look(rider, in: rider) }
        guard let by else { return }
        for rider in others where !still.contains(ObjectIdentifier(rider)) { rider.add(push.go("position.y", by), forKey: "fold-\(push.turn)") }
    }

    /// Чат на экране: найти его слои сейчас. Подъём придёт вместе с сообщением, и ехать надо тем же кадром.
    func meet(_ found: @escaping () -> Void) {
        let end = CACurrentMediaTime() + 1
        FrameEnd.listen(at: FrameEnd.commit - 1) { [weak self] in
            guard let self else { return true }
            findFeed()
            guard feed != nil else { return CACurrentMediaTime() > end }
            found()
            keep()
            return true
        }
    }

    /// Прокрутка бывает и в поле, куда пишут, но та невысокая.
    private func findFeed() {
        find()
        feed = riders.values.map(\.layer).first { $0.bounds.height > page.bounds.height / 3 && Self.list(in: $0) != nil }
    }

    /// Чат сменился чатом или у него другие обои — страница заводит ленте новый слой. Упусти его, и сообщение встанет рывком.
    private func keep() {
        guard !isKeeping else { return }
        isKeeping = true
        FrameEnd.listen(at: FrameEnd.commit - 1) { [weak self] in
            guard let self else { return true }
            if let feed, feed.superlayer == nil { findFeed() }
            isKeeping = feed != nil
            return !isKeeping
        }
    }

    /// Прокрутка внутри подписанного слоя: едет её содержимое, а окно, через которое его видно, стоит.
    private static func list(in layer: CALayer) -> CALayer? {
        layer.delegate is UIScrollView ? layer : layer.sublayers?.lazy.compactMap(list).first
    }

    /// Пока клавиатура стояла, могли появиться новые слои — кнопка «вниз», например. Искать их, когда страница закончит
    /// перекладываться, но до отправки кадра.
    private func lookAgain() {
        guard !isLooking else { return }
        isLooking = true
        FrameEnd.listen(at: FrameEnd.commit - 1) { [weak self] in
            self?.isLooking = false
            self?.find()
            return true
        }
    }

    /// Форма подписывает свои слои, когда поле нажали, — бывает, что клавиатура уже тронулась. Пока она едет, ищем их перед
    /// каждой отправкой кадра.
    private func watch() {
        guard !isWatching else { return }
        isWatching = true
        FrameEnd.listen(at: FrameEnd.commit - 1) { [weak self] in
            guard let self, steps.contains(where: { !$0.isOver }) else {
                self?.isWatching = false
                return true
            }
            find()
            return false
        }
    }

    /// Держать слой в стороне от места, которое ему отвела раскладка.
    private func hold(_ layer: CALayer, at way: Double) {
        guard abs(way) > 0.01 else { return layer.removeAnimation(forKey: "kb") }
        let still = CABasicAnimation(keyPath: "position.y")
        still.isAdditive = true
        still.fromValue = way
        still.toValue = way
        still.fillMode = .both
        still.isRemovedOnCompletion = false
        layer.add(still, forKey: "kb")
    }

    private func undress(_ layer: CALayer) {
        for key in layer.animationKeys() ?? [] where key.hasPrefix("kb") { layer.removeAnimation(forKey: key) }
    }
}
