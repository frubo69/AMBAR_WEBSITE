import UserNotifications

final class SystemCentre: NSObject, NoticeCentre {
    var onTap: (String) -> Void = { _ in }
    var onReply: (Reply) async -> Void = { _ in }

    private static let chat = "чат", answer = "ответить"
    private let centre = UNUserNotificationCenter.current()

    override init() {
        super.init()
        centre.delegate = self
        let reply = UNTextInputNotificationAction(identifier: Self.answer, title: "Ответить", options: [],
                                                  icon: UNNotificationActionIcon(systemImageName: "arrowshape.turn.up.left"),
                                                  textInputButtonTitle: "Отправить", textInputPlaceholder: "Сообщение")
        centre.setNotificationCategories([UNNotificationCategory(identifier: Self.chat, actions: [reply], intentIdentifiers: [])])
    }

    func isAllowed() async -> Bool {
        await withCheckedContinuation { done in
            centre.getNotificationSettings { @Sendable in done.resume(returning: $0.authorizationStatus != .denied && $0.authorizationStatus != .notDetermined) }
        }
    }

    func ask() async { _ = try? await centre.requestAuthorization(options: [.alert, .sound, .badge]) }

    func show(_ notice: Notice) async { try? await centre.add(Self.request(notice)) }

    func showNow(_ notice: Notice) {
        let sent = DispatchSemaphore(value: 0)
        centre.add(Self.request(notice)) { @Sendable _ in sent.signal() }
        _ = sent.wait(timeout: .now() + 1)
    }

    func remove(threads: Set<String>) async {
        guard !threads.isEmpty else { return }
        let ids = await withCheckedContinuation { done in
            centre.getDeliveredNotifications { @Sendable shown in
                done.resume(returning: shown.map(\.request).filter { threads.contains($0.content.threadIdentifier) }.map(\.identifier))
            }
        }
        if !ids.isEmpty { centre.removeDeliveredNotifications(withIdentifiers: ids) }
    }

    func removeAll() {
        centre.removeAllPendingNotificationRequests()
        centre.removeAllDeliveredNotifications()
    }

    func badge(_ count: Int) { centre.setBadgeCount(count) { @Sendable _ in } }

    static func request(_ notice: Notice) -> UNNotificationRequest {
        let content = UNMutableNotificationContent()
        content.title = notice.title
        content.subtitle = notice.subtitle
        content.body = notice.body
        content.threadIdentifier = notice.thread
        content.sound = notice.hasSound ? .default : nil
        if notice.canReply { content.categoryIdentifier = chat }
        return UNNotificationRequest(identifier: notice.id, content: content, trigger: nil)
    }
}

extension SystemCentre: UNUserNotificationCenterDelegate {
    /// Приложение на экране. Что показывать, решено раньше: сообщение открытого чата сюда не доходит.
    nonisolated func userNotificationCenter(_ center: UNUserNotificationCenter, willPresent notification: UNNotification,
                                            withCompletionHandler done: @escaping (UNNotificationPresentationOptions) -> Void) {
        done([.banner, .list, .sound])
    }

    nonisolated func userNotificationCenter(_ center: UNUserNotificationCenter, didReceive response: UNNotificationResponse,
                                            withCompletionHandler done: @escaping () -> Void) {
        let content = response.notification.request.content
        let notice = response.notification.request.identifier
        let thread = content.threadIdentifier, title = content.title, action = response.actionIdentifier
        let text = (response as? UNTextInputNotificationResponse)?.userText
        nonisolated(unsafe) let done = done
        Task { @MainActor in
            if action == Self.answer, let text { await onReply(Reply(notice: notice, room: thread, title: title, text: text)) }
            else if action == UNNotificationDefaultActionIdentifier { onTap(thread) }
            done()                                             // раньше нельзя: система усыпит приложение, и ответ не уйдёт
        }
    }
}
