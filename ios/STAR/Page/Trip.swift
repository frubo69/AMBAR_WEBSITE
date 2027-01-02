import UIKit

/// Проезд по переписке: стрелка вниз, цитата, закреплённое. Ленту именно листают, кадр за кадром: всё, что ушло за экран,
/// веб-вью убирает сразу, и поедь она слоем, как за клавиатурой, прежние сообщения исчезли бы в первый же миг.
final class Trip {
    /// Ход телеграма, один на все проезды: трогается с места мягко, половину пути проходит за 0,12 с, почти весь — за 0,35.
    static let pace = 14.57
    /// Кадр задержался — лента не навёрстывает его рывком, а доезжает чуть позже.
    static let step = 0.025
    /// С какой скоростью едем, точек в секунду, вниз — больше нуля. Новый проезд начинается с неё: цель сменилась, а лента не встала.
    private(set) var speed: Double
    private var beat: Beat?

    init(_ list: UIScrollView, to end: Double, speed: Double = 0) {
        var left = end - Double(list.contentOffset.y)
        self.speed = Self.safe(speed, left)
        beat = Beat { [weak self, weak list] time in
            guard let self, let list, !list.isTracking else { self?.stop(); return }
            (left, self.speed) = Self.next(left, self.speed, after: min(time, Self.step))
            // Последние полточки глаз не видит, а страница ждёт, когда лента встанет.
            list.contentOffset.y = abs(left) < 0.5 ? end : end - left
            if abs(left) < 0.5 { stop() }
        }
    }

    /// Сколько останется и какой станет скорость через time секунд: пружина без отскока, тронутая с ходу.
    static func next(_ left: Double, _ speed: Double, after time: Double) -> (left: Double, speed: Double) {
        let melt = exp(-pace * time), push = pace * left - speed, rest = (left + push * time) * melt
        return (rest, pace * rest - push * melt)
    }

    /// Новое место ближе, чем можно затормозить: едем к нему тише, иначе лента его проскочит.
    static func safe(_ speed: Double, _ left: Double) -> Double {
        speed * left < 0 ? speed : left < 0 ? max(speed, pace * left) : min(speed, pace * left)
    }

    func stop() {
        beat?.stop()
        beat = nil
        speed = 0
    }
}
