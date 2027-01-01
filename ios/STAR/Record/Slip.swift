import CoreGraphics

/// Палец при записи: куда увели и что это значит. Числа — телеграма.
nonisolated struct Slip: Equatable {
    enum Fate { case send, cancel, lock }

    /// Держат дольше — запись; короче — микрофон меняется на камеру.
    static let hold = 0.19
    /// Второе нажатие так скоро — это дрогнул палец.
    static let rest = 0.4

    /// От места, где палец лёг. Считаются только «влево» и «вверх».
    var left = 0.0, up = 0.0

    init(from start: CGPoint = .zero, to now: CGPoint = .zero) {
        left = max(0, start.x - now.x)
        up = max(0, start.y - now.y)
    }

    /// По дороге: далеко влево — отмена, высоко вверх — замок. Отпускать не надо.
    var now: Fate? { left > 150 ? .cancel : up > 110 ? .lock : nil }

    /// Отпустили: решает сторона, в которую увели дальше; хватит и короткого броска.
    func end(speed: CGVector) -> Fate {
        if left > up { return left > 100 || speed.dx < -400 ? .cancel : .send }
        return up > 60 || up > 0 && speed.dy < -400 ? .lock : .send
    }

    /// Чем дальше влево, тем меньше круг.
    var scale: Double { max(0.4, 1 - left / 300) }
    /// Насколько закрыт замок.
    var lock: Double { min(1, up / 105) }
    /// Слова уходят от пальца вдвое медленнее, чем он идёт.
    var hint: Double { max(0, left - 8) / 2 }
}
