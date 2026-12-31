import Foundation

/// Уведомление на экране телефона.
struct Notice: Equatable {
    var id: String
    var title: String
    var subtitle = ""
    var body = ""
    /// Чат: уведомления одного чата лежат стопкой и снимаются вместе.
    var thread = ""
    var canReply = false
    var hasSound = true
}

/// Ответ прямо из уведомления, не открывая приложение.
struct Reply: Equatable {
    /// На какое уведомление ответили.
    var notice: String
    var room: String, title: String, text: String
}

/// Центр уведомлений телефона.
protocol NoticeCentre: AnyObject {
    var onTap: (_ thread: String) -> Void { get set }
    var onReply: (Reply) async -> Void { get set }

    func isAllowed() async -> Bool
    func ask() async
    func show(_ notice: Notice) async
    /// Последнее слово: приложение закрывают, ждать нельзя.
    func showNow(_ notice: Notice)
    func remove(threads: Set<String>) async
    func removeAll()
    func badge(_ count: Int)
}
