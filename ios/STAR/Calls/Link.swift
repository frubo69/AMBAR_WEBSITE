import Foundation
import UIKit

/// Описание соединения: им стороны обмениваются через сервер.
nonisolated struct SDP: Sendable, Equatable {
    enum Kind: String, Sendable { case offer, answer, pranswer, rollback }

    let kind: Kind
    let text: String

    var json: JSON { ["type": .string(kind.rawValue), "sdp": .string(text)] }

    init(kind: Kind, text: String) {
        self.kind = kind
        self.text = text
    }

    init?(_ json: JSON) {
        guard let kind = json["type"].string.flatMap(Kind.init), let text = json["sdp"].string else { return nil }
        self.init(kind: kind, text: text)
    }
}

nonisolated enum LinkState: String, Sendable { case new, connecting, connected, disconnected, failed, closed }

/// Что видно из статистики соединения.
nonisolated struct LinkStats: Sendable, Equatable {
    /// Пакеты голоса, которые пришли. nil — голос ещё не начинался.
    var received: Double?
    var lost = 0.0
    var jitter = 0.0
    /// Громкость, 0…1: своя и собеседника.
    var mine = 0.0
    var theirs = 0.0
    /// Каким путём идёт звук: «host/srflx udp».
    var path = ""
}

/// Соединение с собеседником. Голос и кадры идут мимо сервера; через него — только договорённости.
/// Настоящее — `RTCLink`, в тестах — подставное.
protocol Link: AnyObject {
    var onCandidate: ((JSON) -> Void)? { get set }
    var onState: ((LinkState) -> Void)? { get set }
    /// Появилась дорожка с кадрами собеседника.
    var onVideo: (() -> Void)? { get set }

    var state: LinkState { get }
    /// Никакое предложение сейчас не ждёт ответа.
    var isStable: Bool { get }
    /// Описание собеседника уже принято: кандидатов можно добавлять.
    var hasRemote: Bool { get }
    /// Отпечатки ключей, свой и чужой, — когда соединение собрано.
    var fingerprints: (mine: String, theirs: String)? { get }

    /// Завести в соединении голос. Без микрофона — только слушать.
    func open(mic: Bool)
    var isMicOn: Bool { get set }
    /// Отдать собеседнику камеру; nil — убрать. true — без новых переговоров он её не увидит.
    func send(_ camera: (any Camera)?) -> Bool
    /// Камера заведена, но в договорённости ещё не попала.
    var hasUnsettledCamera: Bool { get }
    /// Куда рисовать кадры собеседника; nil — не рисовать.
    func show(in pane: VideoPane?)

    func offer(restart: Bool) async throws -> SDP
    func answer() async throws -> SDP
    func setLocal(_ sdp: SDP) async throws
    func setRemote(_ sdp: SDP) async throws
    func rollback() async throws
    func add(_ candidate: JSON) async
    /// Свежий пропуск к ретранслятору — в живое соединение.
    func use(ice: [JSON])
    func stats() async -> LinkStats
    func close()
}

nonisolated enum Facing: String, Sendable {
    case user, environment
    var other: Facing { self == .user ? .environment : .user }
}

/// Своя камера. Горит только в разговоре.
protocol Camera: AnyObject {
    /// Включена нами. Снимает ли при этом — решает ещё и система.
    var isOn: Bool { get }
    var isLive: Bool { get }
    var facing: Facing { get }
    /// Система остановила съёмку (false) или вернула её (true).
    var onInterruption: ((Bool) -> Void)? { get set }

    /// Включить; уже включена — повернуть.
    func start(_ facing: Facing) async throws
    func stop()
    /// Вспышка основной камеры, 0…1. Ноль — погасить.
    func torch(_ level: Double)
    func show(in pane: VideoPane?)
}

/// WebRTC, камера и разрешения системы глазами движка.
protocol Media: AnyObject {
    var camera: any Camera { get }
    /// nil — человека ещё не спрашивали.
    var micAllowed: Bool? { get }
    var camAllowed: Bool? { get }
    func askMic() async -> Bool
    func askCam() async -> Bool
    func link(ice: [JSON]) -> (any Link)?
    /// Поднять библиотеку заранее: первый звонок не должен её ждать.
    func warmUp()
}
