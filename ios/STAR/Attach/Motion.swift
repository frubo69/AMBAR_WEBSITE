import UIKit

/// Пружина: насколько быстрая и насколько спокойная (1 — без перелёта).
nonisolated struct Spring {
    let speed: Double, calm: Double

    /// Доля пути через `time` секунд.
    func at(_ time: Double) -> Double {
        guard time > 0 else { return 0 }
        guard calm < 1 else { return 1 - exp(-speed * time) * (1 + speed * time) }
        let sway = speed * (1 - calm * calm).squareRoot()
        return 1 - exp(-calm * speed * time) * (cos(sway * time) + calm * speed / sway * sin(sway * time))
    }

    /// То же движение для слоя: его играет система, главный поток ему не нужен.
    @MainActor func move(_ key: String, _ from: Double, _ to: Double) -> CASpringAnimation {
        let move = CASpringAnimation(keyPath: key)
        move.mass = 1
        move.stiffness = speed * speed
        move.damping = 2 * calm * speed
        move.fromValue = from
        move.toValue = to
        move.duration = move.settlingDuration
        move.preferredFrameRateRange = .fast
        return move
    }
}

extension CAFrameRateRange {
    static let fast = CAFrameRateRange(minimum: 80, maximum: 120, preferred: 120)
}

extension CALayer {
    /// Дорожка из готовых значений через равные доли.
    func play(_ key: String, _ values: [Double], for time: Double, times: [Double]? = nil) {
        let move = CAKeyframeAnimation(keyPath: key)
        move.values = values
        move.keyTimes = times?.map { NSNumber(value: $0) }
        move.duration = time
        move.calculationMode = .linear
        move.preferredFrameRateRange = .fast
        add(move, forKey: key)
    }

    func play(_ key: String, _ colors: [CGColor], times: [Double], for time: Double) {
        let move = CAKeyframeAnimation(keyPath: key)
        move.values = colors
        move.keyTimes = times.map { NSNumber(value: $0) }
        move.duration = time
        add(move, forKey: key)
    }

    /// Перестать двигаться там, где слой сейчас виден.
    func freeze() {
        guard let now = presentation(), animationKeys() != nil else { return }
        let (bounds, position, transform, opacity, radius) = (now.bounds, now.position, now.transform, now.opacity, now.cornerRadius)
        removeAllAnimations()
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        self.bounds = bounds
        self.position = position
        self.transform = transform
        self.opacity = opacity
        cornerRadius = radius
        CATransaction.commit()
    }
}

/// Шторка вырастает из скрепки и сжимается в неё. Числа сняты по кадрам с записи владельца: место доезжает раньше
/// размера, ширина — раньше высоты, а углы по дороге круглее, чем в начале и в конце.
enum Morph {
    static let openX = Spring(speed: 24.5, calm: 0.82), openY = Spring(speed: 31.5, calm: 0.94)
    static let openWidth = Spring(speed: 20, calm: 0.78), openHeight = Spring(speed: 17.5, calm: 0.78)
    static let shutX = Spring(speed: 23, calm: 0.80), shutY = Spring(speed: 22, calm: 0.78)
    static let shutWidth = Spring(speed: 26.5, calm: 0.86), shutHeight = Spring(speed: 33, calm: 0.98)

    /// Скругление через каждые 1/60 секунды; дальше — конечное. Больше половины стороны не бывает: углы сойдутся остриём.
    static func round(open from: CGSize, to: CGSize) -> [Double] {
        [22.5, 40, 60, 80, 95, 98, 90, 80, 66, 55, 47, 41, 38].enumerated().map { index, round in
            let time = Double(index) * step
            return min(round, (from.width + (to.width - from.width) * openWidth.at(time)) / 2, (from.height + (to.height - from.height) * openHeight.at(time)) / 2)
        }
    }

    /// На обратном пути с 80-й миллисекунды это уже круг: скругление — половина ширины.
    static func round(shut from: CGSize, to: CGSize) -> [Double] {
        let first = [57, 85, 95, 92, 84.0]
        return first + (first.count..<17).map { (from.width + (to.width - from.width) * shutWidth.at(Double($0) * step)) / 2 }
    }

    /// Насколько видно содержимое.
    static let openShow: [Double] = [0, 0, 0.15, 0.22, 0.27, 0.33, 0.45, 0.6, 0.74, 0.86, 0.94, 1]
    static let shutShow: [Double] = [1, 0.95, 0.8, 0.62, 0.46, 0.33, 0.2, 0.08, 0]
    static let step = 1.0 / 60
}
