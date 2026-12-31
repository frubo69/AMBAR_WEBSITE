import Foundation
import Security

/// Где лежит вход: переживает перезапуск и доступен на заблокированном телефоне.
protocol Vault: AnyObject {
    func read() -> Account?
    func write(_ account: Account)
    func erase()
    /// Жетоны, с которыми вышли, а сервер об этом ещё не знает.
    var owed: [String] { get set }
}

final class Keychain: Vault {
    private static let login = "вход", exits = "выходы"

    func read() -> Account? { get(Self.login) }
    func write(_ account: Account) { set(account, Self.login) }
    func erase() { delete(Self.login) }

    var owed: [String] {
        get { get(Self.exits) ?? [] }
        set { newValue.isEmpty ? delete(Self.exits) : set(newValue, Self.exits) }
    }

    private func query(_ name: String) -> [CFString: Any] {
        [kSecClass: kSecClassGenericPassword, kSecAttrService: "team.ambar.star", kSecAttrAccount: name]
    }

    private func get<Value: Decodable>(_ name: String) -> Value? {
        var found: CFTypeRef?
        let status = SecItemCopyMatching(query(name).merging([kSecReturnData: true, kSecMatchLimit: kSecMatchLimitOne]) { $1 } as CFDictionary, &found)
        guard status == errSecSuccess, let data = found as? Data else { return nil }
        return try? JSONDecoder().decode(Value.self, from: data)
    }

    private func set(_ value: some Encodable, _ name: String) {
        guard let data = try? JSONEncoder().encode(value) else { return }
        // Телефон в кармане заблокирован, а связь поднимать надо: ключ открыт после первой разблокировки.
        let value: [CFString: Any] = [kSecValueData: data, kSecAttrAccessible: kSecAttrAccessibleAfterFirstUnlockThisDeviceOnly]
        if SecItemUpdate(query(name) as CFDictionary, value as CFDictionary) == errSecItemNotFound {
            SecItemAdd(query(name).merging(value) { $1 } as CFDictionary, nil)
        }
    }

    private func delete(_ name: String) { SecItemDelete(query(name) as CFDictionary) }
}
