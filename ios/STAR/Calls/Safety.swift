import CryptoKit
import Foundation

/// Четыре смайла для сверки. Ключами телефоны меняются через наш сервер, и подменить их на нём возможно; у подменённых
/// отпечатки другие, и смайлы у собеседников разойдутся. Счёт — тот же, что в vendor/ambar-call.js (`_safety`).
nonisolated enum Safety {
    static let alphabet = Array("😀😅😂🤣😊😍🤩😎🤔🤯😴🥳😇🤠🥸😺🐶🐱🦊🐻🐼🐨🐯🦁🐮🐷🐸🐵🐔🐧🦉🦄🐝🦋🐢🐙🦀🐬🐳🦈🌵🌲🍀🌸🌻🌈⭐🔥💧🍎🍌🍇🍓🍒🍑🍕🍔🌮🍦🍩🍪☕⚽🎸").map(String.init)

    /// Отпечаток ключа из описания соединения.
    static func fingerprint(in sdp: String) -> String? {
        guard let match = sdp.firstMatch(of: /a=fingerprint:sha-256 ([0-9A-Fa-f:]+)/) else { return nil }
        return match.1.uppercased()
    }

    /// Порядок отпечатков один у обеих сторон — иначе смайлы разошлись бы и без злоумышленника.
    static func emoji(_ mine: String, _ theirs: String) -> [String] {
        let digest = SHA256.hash(data: Data([mine, theirs].sorted().joined(separator: "|").utf8))
        return digest.prefix(4).map { alphabet[Int($0) % alphabet.count] }
    }
}
