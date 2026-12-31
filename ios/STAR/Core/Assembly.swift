import UIKit

/// Из чего собрано приложение.
enum Assembly {
    static func calls(wire: any Wire, host: any CallHost) -> any Calls {
        CallEngine(wire: wire, host: host, parts: .own)
    }
}

/// Приложение без звонков: оболочка живёт и проверяется отдельно от них.
final class NoCalls: Calls {
    let under = UIView(), over = UIView()
    let isBusy = false
    let state: JSON = [:]

    func server(_ t: String, _ message: Fields) {}
    func wireWentDown() {}
    func page(_ op: String, _ fields: Fields) {}
    func sync() {}
}
