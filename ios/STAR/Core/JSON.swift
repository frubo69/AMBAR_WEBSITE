import Foundation

/// Любое значение JSON. Сообщения страницы, сервера и движка едут в нём как есть: поле, о котором
/// приложение не знает, по дороге не теряется.
nonisolated enum JSON: Sendable, Hashable {
    case null
    case bool(Bool)
    case number(Double)
    case string(String)
    case array([JSON])
    case object([String: JSON])
}

typealias Fields = [String: JSON]

nonisolated extension JSON {
    subscript(key: String) -> JSON {
        guard case .object(let fields) = self else { return .null }
        return fields[key] ?? .null
    }

    var string: String? { if case .string(let value) = self { value } else { nil } }
    var double: Double? { if case .number(let value) = self { value } else { nil } }
    var int: Int? { double.flatMap { Int(exactly: $0.rounded()) } }
    var array: [JSON]? { if case .array(let value) = self { value } else { nil } }
    var fields: Fields? { if case .object(let value) = self { value } else { nil } }
    var isNull: Bool { self == .null }

    /// Так же, как `!!значение` в JS: страница и сервер шлют и `true`, и `1`.
    var isTrue: Bool {
        switch self {
        case .null: false
        case .bool(let value): value
        case .number(let value): value != 0 && !value.isNaN
        case .string(let value): !value.isEmpty
        case .array, .object: true
        }
    }
}

// MARK: - туда и обратно

nonisolated extension JSON {
    /// Из объектов Foundation: `JSONSerialization`, тело сообщения веб-вью.
    init(foundation value: Any?) {
        switch value {
        case let value as JSON: self = value
        case let value as NSNumber:
            self = CFGetTypeID(value) == CFBooleanGetTypeID() ? .bool(value.boolValue) : .number(value.doubleValue)
        case let value as String: self = .string(value)
        case let value as [Any]: self = .array(value.map(JSON.init(foundation:)))
        case let value as [String: Any]: self = .object(value.mapValues(JSON.init(foundation:)))
        default: self = .null
        }
    }

    init(parsing data: Data) throws {
        self.init(foundation: try JSONSerialization.jsonObject(with: data, options: .fragmentsAllowed))
    }

    init(parsing text: String) throws { try self.init(parsing: Data(text.utf8)) }

    var foundation: Any {
        switch self {
        case .null: NSNull()
        case .bool(let value): value
        case .number(let value): value.isFinite ? value : NSNull()
        case .string(let value): value
        case .array(let value): value.map(\.foundation)
        case .object(let value): value.mapValues(\.foundation)
        }
    }

    var data: Data {
        // Значения только из набора выше — отказать тут нечему.
        (try? JSONSerialization.data(withJSONObject: foundation, options: [.fragmentsAllowed, .withoutEscapingSlashes, .sortedKeys])) ?? Data("null".utf8)
    }

    var text: String { String(decoding: data, as: UTF8.self) }
}

// MARK: - буквально

nonisolated extension JSON: ExpressibleByStringLiteral, ExpressibleByBooleanLiteral, ExpressibleByIntegerLiteral,
    ExpressibleByFloatLiteral, ExpressibleByArrayLiteral, ExpressibleByDictionaryLiteral, ExpressibleByNilLiteral {
    init(stringLiteral value: String) { self = .string(value) }
    init(booleanLiteral value: Bool) { self = .bool(value) }
    init(integerLiteral value: Int) { self = .number(Double(value)) }
    init(floatLiteral value: Double) { self = .number(value) }
    init(arrayLiteral elements: JSON...) { self = .array(elements) }
    init(dictionaryLiteral elements: (String, JSON)...) { self = .object(Dictionary(elements, uniquingKeysWith: { $1 })) }
    init(nilLiteral: ()) { self = .null }
}
