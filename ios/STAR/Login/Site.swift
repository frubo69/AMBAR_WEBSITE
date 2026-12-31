import Foundation

/// Где живёт сервер.
enum Site {
    /// Рабочий STAR. На стенде — адрес из аргументов запуска: `-base http://127.0.0.1:8903`.
    static let star: URL = {
        #if STAND
        if let text = UserDefaults.standard.string(forKey: "base"), let url = URL(string: text) { return url }
        #endif
        return URL(string: "https://150-241-70-116.sslip.io")!
    }()

    /// Ссылку пробы берём только на свой сервер: по чужой в приложение вошла бы чужая страница.
    static func isOurs(_ url: URL) -> Bool {
        #if STAND
        if url.host == "127.0.0.1" { return true }
        #endif
        return url.scheme == "https" && url.host == "150-241-70-116.sslip.io"
    }
}

/// Кто вошёл и куда.
enum Account: Codable, Equatable {
    /// STAR: жетон выдал сервер после «Войти» в телеграме.
    case star(token: String, name: String)
    /// Проба по ссылке: ключ из неё, человека выбирают на самой странице.
    case trial(base: URL, key: String, who: String, name: String)

    var base: URL {
        switch self {
        case .star: Site.star
        case .trial(let base, _, _, _): base
        }
    }

    var isTrial: Bool { if case .trial = self { true } else { false } }
}

extension Account {
    /// Ссылка пробы: `https://…:8443/#ключ` или `#ключ.кто`, хоть одна в буфере, хоть посреди сообщения.
    init?(link text: String) {
        guard let match = text.firstMatch(of: /(https?:\/\/[^\s#]+)#([A-Za-z0-9_\-]{8,})(?:\.([A-Za-z0-9_]+))?/),
              let url = URL(string: String(match.1)), Site.isOurs(url), let base = url.origin else { return nil }
        self = .trial(base: base, key: String(match.2), who: match.3.map(String.init) ?? "", name: "")
    }

    /// Адрес страницы. Подпись и ключ — после «#»: до сервера и его журналов такой хвост не доходит.
    func page(pass: String) -> URL? {
        switch self {
        case .star:
            var parts = URLComponents(url: base.appending(path: "owner/"), resolvingAgainstBaseURL: false)
            parts?.percentEncodedFragment = [
                "tgWebAppData=\(pass.asComponent)", "tgWebAppVersion=9.1", "tgWebAppPlatform=ios",
                "tgWebAppThemeParams=\(TelegramRole.theme.text.asComponent)",
            ].joined(separator: "&")
            return parts?.url
        case .trial(_, let key, let who, _):
            var parts = URLComponents(url: base.appending(path: "/"), resolvingAgainstBaseURL: false)
            parts?.percentEncodedFragment = who.isEmpty ? key : "\(key).\(who)"
            return parts?.url
        }
    }
}

extension URL {
    /// Схема, хозяин и порт — всё, чем браузер отличает «свою» страницу от чужой.
    nonisolated var origin: URL? {
        guard let scheme, let host else { return nil }
        var parts = URLComponents()
        parts.scheme = scheme
        parts.host = host
        parts.port = port
        return parts.url
    }

    /// Адрес сокета на том же сервере.
    nonisolated func socket(_ path: String) -> URL? {
        var parts = URLComponents(url: appending(path: path), resolvingAgainstBaseURL: false)
        parts?.scheme = scheme == "http" ? "ws" : "wss"
        return parts?.url
    }
}

extension String {
    /// То же, что `encodeURIComponent` в JS.
    nonisolated var asComponent: String {
        let plain = CharacterSet(charactersIn: "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_.!~*'()")
        return addingPercentEncoding(withAllowedCharacters: plain) ?? ""
    }
}
