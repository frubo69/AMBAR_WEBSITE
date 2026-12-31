#if STAND
import Foundation
import Network

/// Управление стендом: `GET /state`, `GET /shot`, `POST /js` (тело — код, ответ — значение), `POST /do/<команда>` (тело — JSON).
final class StandServer {
    private let listener: NWListener
    private unowned let stand: Stand

    init?(port: UInt16, stand: Stand) {
        let parameters = NWParameters.tcp
        parameters.requiredLocalEndpoint = .hostPort(host: "127.0.0.1", port: .init(integerLiteral: port))
        parameters.allowLocalEndpointReuse = true
        guard let listener = try? NWListener(using: parameters) else { return nil }
        self.listener = listener
        self.stand = stand
        listener.newConnectionHandler = { [weak self] connection in
            MainActor.assumeIsolated {
                connection.start(queue: .main)
                self?.read(connection, Data())
            }
        }
        listener.start(queue: .main)
    }

    private func read(_ connection: NWConnection, _ before: Data) {
        connection.receive(minimumIncompleteLength: 1, maximumLength: 1 << 20) { [weak self] data, _, isDone, error in
            MainActor.assumeIsolated {
                guard let self, let data, error == nil else { return connection.cancel() }
                let all = before + data
                guard let cut = all.range(of: Data("\r\n\r\n".utf8)) else { return self.read(connection, all) }
                let head = String(decoding: all[..<cut.lowerBound], as: UTF8.self).components(separatedBy: "\r\n")
                let length = head.compactMap { $0.lowercased().hasPrefix("content-length:") ? Int($0.dropFirst(15).trimmingCharacters(in: .whitespaces)) : nil }.first ?? 0
                let body = all[cut.upperBound...]
                guard body.count >= length || isDone else { return self.read(connection, all) }
                let path = head[0].split(separator: " ").dropFirst().first.map(String.init) ?? "/"
                Task { await self.answer(connection, path, Data(body)) }
            }
        }
    }

    private func answer(_ connection: NWConnection, _ path: String, _ body: Data) async {
        var type = "application/json; charset=utf-8", reply = Data()
        switch path {
        case "/state": reply = stand.state().data
        case "/shot":
            type = "image/png"
            reply = await stand.picture() ?? Data()
        case "/js":
            guard let web = stand.shell.page?.web else { reply = Data("null".utf8); break }
            do {
                let value = try await web.callAsyncJavaScript(String(decoding: body, as: UTF8.self), contentWorld: .page)
                reply = JSON(foundation: value).data
            } catch { reply = JSON.object(["ошибка": .string("\(error)")]).data }
        default:
            guard path.hasPrefix("/do/") else { break }
            reply = await stand.command(String(path.dropFirst(4)), (try? JSON(parsing: body)) ?? [:]).data
        }
        let head = "HTTP/1.1 200 OK\r\nContent-Type: \(type)\r\nContent-Length: \(reply.count)\r\nConnection: close\r\n\r\n"
        connection.send(content: Data(head.utf8) + reply, completion: .contentProcessed { _ in connection.cancel() })
    }
}
#endif
