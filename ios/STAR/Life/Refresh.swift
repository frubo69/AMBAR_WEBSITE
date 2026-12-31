import BackgroundTasks

/// Запасной путь: раз в четверть часа, а то и реже, система сама поднимает приложение — даже то, что выгрузила.
protocol Refresh: AnyObject {
    /// Звать до конца запуска: позже система не примет.
    func register(_ work: @escaping () async -> Void)
    func schedule()
    func cancel()
}

final class SystemRefresh: Refresh {
    private static let id = "\(Bundle.main.bundleIdentifier ?? "").refresh"

    func register(_ work: @escaping () async -> Void) {
        BGTaskScheduler.shared.register(forTaskWithIdentifier: Self.id, using: .main) { task in
            nonisolated(unsafe) let task = task
            MainActor.assumeIsolated {
                self.schedule()                              // следующую просим сразу: эта может и не успеть
                let run = Task {
                    await work()
                    task.setTaskCompleted(success: !Task.isCancelled)
                }
                task.expirationHandler = { @Sendable in run.cancel() }
            }
        }
    }

    func schedule() {
        let request = BGAppRefreshTaskRequest(identifier: Self.id)
        request.earliestBeginDate = Date(timeIntervalSinceNow: 15 * 60)
        do { try BGTaskScheduler.shared.submit(request) } catch { Log.life.error("обновление не назначено: \((error as NSError).code)") }
    }

    func cancel() { BGTaskScheduler.shared.cancel(taskRequestWithIdentifier: Self.id) }
}
