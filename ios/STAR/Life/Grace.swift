import UIKit

/// Отсрочка: ушли из приложения, а дело не кончено. Просить её надо заранее, ещё на экране. Система даёт до полуминуты, дальше
/// отпускаем сами — иначе она закроет приложение.
final class Grace {
    private var task = UIBackgroundTaskIdentifier.invalid

    isolated deinit { letGo() }

    func hold() {
        guard task == .invalid else { return }
        task = UIApplication.shared.beginBackgroundTask { [weak self] in self?.letGo() }
    }

    func letGo() {
        guard task != .invalid else { return }
        UIApplication.shared.endBackgroundTask(task)
        task = .invalid
    }
}
