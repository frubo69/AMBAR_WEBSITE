import Foundation

/// Почему сервер не ответил как надо.
enum Trouble: Error, Equatable {
    case offline
    case refused(status: Int, code: String, text: String)

    /// Доступ снят: этот вход закрыли, ключ пробы сменили.
    var isGone: Bool {
        guard case .refused(let status, let code, _) = self else { return false }
        return status == 401 && code == "gone" || status == 403 && code == "key"
    }
}

/// Запросы к нашему серверу.
struct Server {
    typealias Carrier = @Sendable (URLRequest) async throws -> (Data, Int)

    enum Pass {
        case none
        case bearer(String)
        case tma(String)
    }

    let base: URL
    let carry: Carrier

    func post(_ path: String, _ body: JSON = [:], _ pass: Pass = .none) async throws -> JSON {
        var request = request(path, pass)
        request.httpMethod = "POST"
        request.httpBody = body.data
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        return try await answer(request)
    }

    func get(_ path: String, _ pass: Pass = .none) async throws -> JSON { try await answer(request(path, pass)) }

    private func request(_ path: String, _ pass: Pass) -> URLRequest {
        var request = URLRequest(url: base.appending(path: path), cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: 20)
        switch pass {
        case .none: break
        case .bearer(let token): request.setValue("Bearer \(token)", forHTTPHeaderField: "Authorization")
        case .tma(let text): request.setValue("tma \(text)", forHTTPHeaderField: "Authorization")
        }
        return request
    }

    private func answer(_ request: URLRequest) async throws -> JSON {
        let data: Data, status: Int
        do { (data, status) = try await carry(request) } catch { throw Trouble.offline }
        let body = try? JSON(parsing: data)
        guard (200..<300).contains(status), let body else {
            throw Trouble.refused(status: status, code: body?["code"].string ?? "", text: body?["error"].string ?? "")
        }
        return body
    }
}

extension URLSession {
    /// Без кеша и куки: каждый ответ — свежий, следов на диске нет.
    nonisolated static let star: URLSession = {
        let configuration = URLSessionConfiguration.ephemeral
        configuration.urlCache = nil
        configuration.httpShouldSetCookies = false
        return URLSession(configuration: configuration)
    }()
}

extension Server {
    static let network: Carrier = { request in
        let (data, response) = try await URLSession.star.data(for: request)
        return (data, (response as? HTTPURLResponse)?.statusCode ?? 0)
    }
}
