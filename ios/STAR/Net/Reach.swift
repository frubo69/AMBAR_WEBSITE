import Foundation
import Network

/// Сеть телефона: появилась, пропала, сменилась.
protocol Reach: AnyObject {
    /// `true` — сеть есть. Зовут на каждую смену, в том числе с вайфая на сотовую.
    func watch(_ change: @escaping @MainActor (Bool) -> Void)
}

final class PathReach: Reach {
    private let monitor = NWPathMonitor()

    func watch(_ change: @escaping @MainActor (Bool) -> Void) {
        monitor.pathUpdateHandler = { path in
            let alive = path.status == .satisfied
            MainActor.assumeIsolated { change(alive) }
        }
        monitor.start(queue: .main)
    }
}
