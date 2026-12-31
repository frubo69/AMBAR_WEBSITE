import OSLog

/// Журнал телефона. Имена, тексты и подписи входа сюда не пишем.
nonisolated enum Log {
    static let wire = Logger(subsystem: "team.ambar.star", category: "связь")
    static let page = Logger(subsystem: "team.ambar.star", category: "страница")
    static let notes = Logger(subsystem: "team.ambar.star", category: "уведомления")
    static let life = Logger(subsystem: "team.ambar.star", category: "фон")
}
