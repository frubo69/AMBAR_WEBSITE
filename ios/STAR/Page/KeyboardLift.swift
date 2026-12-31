import UIKit

/// Слои страницы, которые едут за клавиатурой.
///
/// Раскладок у чата и у формы две: высокая, когда клавиатуры нет, и короткая, когда она стоит. Дорогу между ними
/// проезжает приложение: кладёт на слои ленты, поля, подвала ту же пружину, что система на клавиатуру, и тем же кадром.
/// Страница могла бы ехать сама, но её кадр всегда приходит следом, и поле отставало бы.
///
/// Какие слои двигать и насколько поднята их раскладка, страница пишет в их матрицу — в ячейки, от которых плоская
/// картинка не меняется. Подпись приходит вместе с раскладкой, одним кадром, поэтому подмены не видно.
final class KeyboardLift {
    private struct Sign: Equatable {
        /// На сколько точек раскладка уже поднята.
        let lifted: Double
        /// Какую часть пути проходит слой.
        let share: Double
        /// Сколько под слоем было без клавиатуры: пока она не выше, он стоит.
        let rest: Double

        /// `matrix3d(1,0,0,0, 0,1,0,0, .007,доля,1,было ÷ миллион, 0,0,подъём ÷ миллион,1)`
        init?(_ matrix: CATransform3D) {
            guard abs(matrix.m31 - 0.007) < 0.000_01 else { return nil }
            lifted = matrix.m43 * 1_000_000
            share = matrix.m32
            rest = matrix.m34 * 1_000_000
        }

        /// Насколько слой выше своего обычного места, когда клавиатура поднялась на `level`.
        func way(_ level: Double) -> Double { max(0, level - rest) * share }
    }

    private struct Rider {
        let layer: CALayer
        var sign: Sign
        let watch: NSKeyValueObservation
    }

    private struct Step {
        let key: String, from: Double, to: Double, ride: CABasicAnimation
        var start: Double?
        var isOver: Bool { start.map { $0 + ride.duration < CACurrentMediaTime() } ?? false }
    }

    private let page: CALayer
    private var riders: [ObjectIdentifier: Rider] = [:]
    private var steps: [Step] = []
    private var count = 0
    /// Насколько низ чата выше своего обычного места — там, куда он едет.
    private(set) var level = 0.0
    private var isLooking = false
    private var isWatching = false

    init(page: CALayer) { self.page = page }

    /// Остаток дороги — для того, что растёт с места, которое ещё едет.
    var rides: [CABasicAnimation] { steps.filter { !$0.isOver }.compactMap { ride($0, by: $0.to - $0.from) } }

    /// Поднять или опустить низ чата. Без `ride` — встаёт сразу.
    func move(to level: Double, with ride: CABasicAnimation?) {
        steps.removeAll(where: \.isOver)
        if let ride {
            count += 1
            steps.append(Step(key: "kb-\(count)", from: self.level, to: level, ride: ride))
            watch()
        } else {
            riders.values.forEach { undress($0.layer) }
            steps = []
        }
        self.level = level
        find()
    }

    /// Клавиатура тронулась в эту секунду: слою, который появится по дороге, ехать с неё же.
    func started(at time: Double) {
        guard let last = steps.indices.last else { return }
        steps[last].start = time
    }

    func drop() {
        riders.values.forEach { undress($0.layer) }
        riders = [:]
        steps = []
        level = 0
    }

    /// Обойти слои страницы: какие подписаны сейчас.
    func find() {
        var found: Set<ObjectIdentifier> = []
        func look(_ layer: CALayer) {
            if let sign = Sign(layer.transform) {
                found.insert(ObjectIdentifier(layer))
                dress(layer, sign)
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
        if before == nil {
            let watch = layer.observe(\.transform) { [weak self] _, _ in MainActor.assumeIsolated { self?.changed(id) } }
            riders[id] = Rider(layer: layer, sign: sign, watch: watch)
        }
        riders[id]?.sign = sign
        hold(layer, at: sign.way(sign.lifted) - sign.way(level))
        let isNew = before?.share != sign.share || before?.rest != sign.rest
        for step in steps where isNew || layer.animation(forKey: step.key) == nil {
            guard !step.isOver, let ride = ride(step, by: sign.way(step.to) - sign.way(step.from)) else { continue }
            layer.add(ride, forKey: step.key)
        }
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
        guard let sign = Sign(rider.layer.transform) else {
            undress(rider.layer)
            riders[id] = nil
            return
        }
        guard rider.sign != sign else { return }
        dress(rider.layer, sign)
        lookAgain()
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
