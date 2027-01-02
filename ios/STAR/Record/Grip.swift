import UIKit

/// Палец на странице: где лёг, куда ведут и как быстро. Запись начинает страница словом «нажали», а дальше его ведёт
/// приложение: занятая страница ему не мешает.
final class Grip: UIGestureRecognizer, UIGestureRecognizerDelegate {
    struct Finger {
        let start: CGPoint, at: TimeInterval
        var now: CGPoint
        var speed = CGVector.zero
        /// Когда палец убрали.
        var gone: TimeInterval?
        var isDown: Bool { gone == nil }
    }

    /// Последнее касание. Страница узнаёт о нём чуть позже, чем оно случилось, — и чем, бывает, кончилось.
    private(set) var finger: Finger?
    var onMove: () -> Void = {}
    /// Палец убрали; «потерян» — его забрала система.
    var onEnd: (_ isLost: Bool) -> Void = { _ in }
    private weak var touch: UITouch?
    private var isTaken = false
    private var past: [(at: TimeInterval, place: CGPoint)] = []

    init() {
        super.init(target: nil, action: nil)
        delaysTouchesEnded = false
        delegate = self
    }

    /// Запись пошла: остальным жестам это касание больше не нужно.
    func take() {
        guard finger?.isDown == true, touch != nil else { return }
        isTaken = true
        state = .began
    }

    /// Ленты под пальцем: те, что листаются только вверх и вниз.
    var lists: [UIScrollView] {
        (touch?.gestureRecognizers ?? []).compactMap { gesture in
            guard let list = gesture.view as? UIScrollView, list.panGestureRecognizer === gesture, list.superview !== view else { return nil }
            return list.contentSize.width <= list.bounds.width + 0.5 ? list : nil
        }
    }

    /// Лентам это касание больше не нужно: они встают, где были, и ждут следующего.
    func halt() {
        for list in lists {
            list.panGestureRecognizer.isEnabled = false
            list.panGestureRecognizer.isEnabled = true
        }
    }

    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent) {
        for new in touches {
            guard touch == nil else { ignore(new, for: event); continue }
            touch = new
            let place = new.location(in: view)
            finger = Finger(start: place, at: new.timestamp, now: place)
            past = [(new.timestamp, place)]
        }
    }

    override func touchesMoved(_ touches: Set<UITouch>, with event: UIEvent) {
        guard let touch, touches.contains(touch) else { return }
        follow(touch)
        if isTaken { state = .changed }
        onMove()
    }

    override func touchesEnded(_ touches: Set<UITouch>, with event: UIEvent) { finish(touches, isLost: false) }
    override func touchesCancelled(_ touches: Set<UITouch>, with event: UIEvent) { finish(touches, isLost: true) }

    private func finish(_ touches: Set<UITouch>, isLost: Bool) {
        guard let touch, touches.contains(touch) else { return }
        follow(touch)
        finger?.gone = touch.timestamp
        self.touch = nil
        state = isTaken ? (isLost ? .cancelled : .ended) : .failed
        onEnd(isLost)
    }

    private func follow(_ touch: UITouch) {
        let place = touch.location(in: view), now = touch.timestamp
        past.append((now, place))
        past.removeAll { now - $0.at > 0.1 }
        if let first = past.first, now - first.at > 0.004 {
            finger?.speed = CGVector(dx: (place.x - first.place.x) / (now - first.at), dy: (place.y - first.place.y) / (now - first.at))
        } else if past.count == 1 {
            finger?.speed = .zero                           // палец стоял
        }
        finger?.now = place
    }

    override func reset() {
        super.reset()
        // Жест кончился без нас: выше него сработал чужой.
        if finger?.isDown == true {
            finger?.gone = ProcessInfo.processInfo.systemUptime
            touch = nil
            onEnd(true)
        }
        isTaken = false
    }

    nonisolated func gestureRecognizer(_ gesture: UIGestureRecognizer, shouldRecognizeSimultaneouslyWith other: UIGestureRecognizer) -> Bool { true }
}
