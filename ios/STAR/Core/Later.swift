import Foundation

/// Отложенное дело. Отменить можно в любой миг, выполнится не больше одного раза.
final class Delayed {
    private var work: (() -> Void)?
    init(_ work: @escaping () -> Void) { self.work = work }

    func run() {
        let work = work
        self.work = nil
        work?()
    }

    func cancel() { work = nil }
}

/// Часы приложения. В тестах время двигают руками.
protocol Later: AnyObject {
    var now: Date { get }
    @discardableResult func after(_ seconds: Double, _ work: @escaping () -> Void) -> Delayed
}

final class MainLater: Later {
    var now: Date { Date() }

    @discardableResult func after(_ seconds: Double, _ work: @escaping () -> Void) -> Delayed {
        let delayed = Delayed(work)
        DispatchQueue.main.asyncAfter(deadline: .now() + seconds) { MainActor.assumeIsolated { delayed.run() } }
        return delayed
    }
}
