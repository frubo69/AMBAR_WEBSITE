import Foundation

/// Одна попытка соединения: открыли, поговорили, закрылась. Новое соединение — новая линия.
protocol Line: AnyObject {
    /// `onClose` зовут один раз; код — тот, с которым закрыл сервер, или 0, если связь просто пропала.
    func open(onText: @escaping (String) -> Void, onClose: @escaping (Int) -> Void)
    func send(_ text: String)
    func ping(_ pong: @escaping @MainActor (Bool) -> Void)
    func close()
}

final class WebLine: Line {
    private let task: URLSessionWebSocketTask

    init(_ url: URL) {
        task = URLSession.star.webSocketTask(with: url)
        task.maximumMessageSize = 8 << 20
        task.priority = URLSessionTask.highPriority
    }

    func open(onText: @escaping (String) -> Void, onClose: @escaping (Int) -> Void) {
        task.resume()
        Task { [task] in
            while true {
                do {
                    switch try await task.receive() {
                    case .string(let text): onText(text)
                    case .data(let data): onText(String(decoding: data, as: UTF8.self))
                    @unknown default: break
                    }
                } catch {
                    onClose(task.closeCode.rawValue)
                    return
                }
            }
        }
    }

    func send(_ text: String) { task.send(.string(text)) { _ in } }

    func ping(_ pong: @escaping @MainActor (Bool) -> Void) {
        task.sendPing { error in
            let alive = error == nil
            Task { @MainActor in pong(alive) }
        }
    }

    func close() { task.cancel(with: .normalClosure, reason: nil) }
}
