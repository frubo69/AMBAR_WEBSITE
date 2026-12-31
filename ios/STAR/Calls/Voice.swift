import Foundation

/// Куда идёт голос и куда его можно пустить.
nonisolated struct Route: Equatable, Sendable {
    enum Kind: String, Sendable { case receiver, speaker, bluetooth, wired, car }

    struct Port: Equatable, Sendable {
        let id: String, name: String, kind: Kind

        static let receiver = Port(id: "receiver", name: "iPhone", kind: .receiver)
        static let speaker = Port(id: "speaker", name: "Динамик", kind: .speaker)

        var json: JSON { ["id": .string(id), "name": .string(name), "kind": .string(kind.rawValue)] }
    }

    var current: Port
    var list: [Port]

    var fields: Fields {
        ["id": .string(current.id), "name": .string(current.name), "kind": .string(current.kind.rawValue),
         "speaker": .bool(current.kind == .speaker), "list": .array(list.map(\.json))]
    }
}

/// Звуковая сессия звонка: режим, куда идёт голос, датчик у уха. Настоящая — `PhoneVoice`.
protocol Voice: AnyObject {
    var route: Route? { get }
    var onRoute: ((Route) -> Void)? { get set }
    /// Звук не включился. Пробовать дальше — его дело, а знать об этом надо и серверу.
    var onTrouble: ((String) -> Void)? { get set }

    /// Звонок начинается: категория и режим. Включать звук ещё рано — это сделает система, когда мы вернёмся отсюда.
    func begin(video: Bool) async
    /// Система включила звук.
    func activated()
    /// Система забрала звук.
    func deactivated()
    /// Включить самим: системного экрана нет или система промолчала. Подтвердит позже и она — ничего не сломается.
    func activate()
    /// В разговоре появились или пропали кадры.
    func video(_ on: Bool)
    /// Разговор идёт: у уха экран гаснет от датчика.
    func talking(_ on: Bool)
    /// Человек выбрал устройство; nil — показать системный выбор.
    func choose(_ id: String?)
    /// Звонок отложен системой ради другого.
    func hold(_ on: Bool)
    /// Звонок кончился: выбор забыт, звук выключен, кто бы его ни включал. Возвращается, когда телефон его отпустил.
    func end() async
}
