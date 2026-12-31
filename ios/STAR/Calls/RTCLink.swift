import Foundation
import LiveKitWebRTC
import os

/// Соединение WebRTC. Своё пишет только здесь; снаружи — `Link`.
final class RTCLink: Link {
    var onCandidate: ((JSON) -> Void)?
    var onState: ((LinkState) -> Void)?
    var onVideo: (() -> Void)?

    /// Видео — не больше: голос важнее картинки, а на сотовой она съела бы весь канал.
    static let videoBitrate = 600_000, videoFrames = 24
    private static let stream = "ambar"

    private let factory: LKRTCPeerConnectionFactory
    private let audio: LKRTCMediaConstraints?
    /// Второй, кто смотрит на кадры собеседника, — стенд.
    private let eyes: (any LKRTCVideoRenderer)?
    private let events: Events
    private let pc: LKRTCPeerConnection
    private var mic: LKRTCAudioTrack?
    private var camera: LKRTCVideoTrack?
    private var remote: LKRTCVideoTrack?
    private weak var pane: VideoPane?

    init?(_ factory: LKRTCPeerConnectionFactory, ice: [JSON], audio: LKRTCMediaConstraints? = nil,
          eyes: (any LKRTCVideoRenderer)? = nil) {
        let events = Events()
        let setup = Self.setup(ice)
        guard let pc = factory.peerConnection(with: setup, constraints: Self.plain, delegate: events) else { return nil }
        (self.factory, self.audio, self.eyes, self.events, self.pc) = (factory, audio, eyes, events, pc)
        events.sink = { [weak self] event in
            // Одна очередь — один порядок: кандидаты и состояния приходят из потоков библиотеки.
            DispatchQueue.main.async { self?.got(event) }
        }
    }

    private static let plain = LKRTCMediaConstraints(mandatoryConstraints: nil, optionalConstraints: nil)

    private static func setup(_ ice: [JSON]) -> LKRTCConfiguration {
        let setup = LKRTCConfiguration()
        setup.sdpSemantics = .unifiedPlan
        // Телефон переходит с вайфая на сотовую посреди разговора: новые пути ищутся всё время, а не один раз.
        setup.continualGatheringPolicy = .gatherContinually
        setup.iceServers = servers(ice)
        return setup
    }

    private static func servers(_ ice: [JSON]) -> [LKRTCIceServer] {
        ice.compactMap { server in
            let urls = server["urls"].array?.compactMap(\.string) ?? server["urls"].string.map { [$0] } ?? []
            guard !urls.isEmpty else { return nil }
            return LKRTCIceServer(urlStrings: urls, username: server["username"].string, credential: server["credential"].string)
        }
    }

    // MARK: состояние

    var state: LinkState { LinkState(pc.connectionState) }
    var isStable: Bool { pc.signalingState == .stable }
    var hasRemote: Bool { pc.remoteDescription != nil }

    var fingerprints: (mine: String, theirs: String)? {
        guard let mine = pc.localDescription.flatMap({ Safety.fingerprint(in: $0.sdp) }),
              let theirs = pc.remoteDescription.flatMap({ Safety.fingerprint(in: $0.sdp) }) else { return nil }
        return (mine, theirs)
    }

    private func got(_ event: Event) {
        switch event {
        case .candidate(let candidate): onCandidate?(candidate)
        case .state(let state): onState?(state)
        case .video(let receiver):
            let track = pc.receivers.first { $0.receiverId == receiver }?.track as? LKRTCVideoTrack
            guard let track, track.trackId != remote?.trackId else { return }
            let pane = pane
            show(in: nil)
            remote = track
            if let eyes { track.add(eyes) }
            show(in: pane)
            onVideo?()
        }
    }

    // MARK: голос и кадры

    func open(mic: Bool) {
        guard mic else {
            let listen = LKRTCRtpTransceiverInit()
            listen.direction = .recvOnly
            pc.addTransceiver(of: .audio, init: listen)
            return
        }
        let track = factory.audioTrack(with: factory.audioSource(with: audio), trackId: "voice")
        self.mic = track
        pc.add(track, streamIds: [Self.stream])
    }

    var isMicOn: Bool {
        get { mic?.isEnabled ?? false }
        set { mic?.isEnabled = newValue }
    }

    /// Кто в соединении отправляет картинку. По своей дорожке искать нельзя: у выключенной камеры её нет, и включение
    /// завело бы вторую картинку вместо возврата первой. Приёмник чужой камеры не годится: он только слушает.
    private var videoSender: LKRTCRtpTransceiver? {
        pc.transceivers.first { place in
            guard place.mediaType == .video, !place.isStopped else { return false }
            return place.sender.track != nil || (place.direction != .recvOnly && place.direction != .inactive)
        }
    }

    func send(_ camera: (any Camera)?) -> Bool {
        self.camera = (camera as? RTCCamera)?.track
        guard let track = self.camera else {
            videoSender?.sender.track = nil
            return false
        }
        if let place = videoSender {
            place.sender.track = track
            limit(place.sender)
            return hasUnsettledCamera
        }
        if let sender = pc.add(track, streamIds: [Self.stream]) { limit(sender) }
        return true
    }

    var hasUnsettledCamera: Bool {
        guard camera != nil, let place = videoSender else { return false }
        var now = LKRTCRtpTransceiverDirection.inactive
        // Место бывает и согласовано, но только на приём: собеседник включил камеру раньше нас.
        return !place.currentDirection(&now) || (now != .sendRecv && now != .sendOnly)
    }

    private func limit(_ sender: LKRTCRtpSender) {
        let settings = sender.parameters
        for encoding in settings.encodings {
            encoding.maxBitrateBps = NSNumber(value: Self.videoBitrate)
            encoding.maxFramerate = NSNumber(value: Self.videoFrames)
        }
        sender.parameters = settings
    }

    /// Предел картинки, каким его помнит WebRTC: бит в секунду и кадров.
    var videoLimit: [Int]? {
        guard let encoding = videoSender?.sender.parameters.encodings.first else { return nil }
        return [encoding.maxBitrateBps?.intValue ?? 0, encoding.maxFramerate?.intValue ?? 0]
    }

    func show(in pane: VideoPane?) {
        if let canvas = self.pane?.canvas { remote?.remove(canvas) }
        self.pane?.close()
        self.pane = pane
        if let pane, let remote { remote.add(pane.open()) }
    }

    // MARK: переговоры

    func offer(restart: Bool) async throws -> SDP {
        let how = restart ? LKRTCMediaConstraints(
            mandatoryConstraints: [kLKRTCMediaConstraintsIceRestart: kLKRTCMediaConstraintsValueTrue],
            optionalConstraints: nil) : Self.plain
        return try await withCheckedThrowingContinuation { done in
            pc.offer(for: how) { @Sendable sdp, error in Self.finish(done, sdp, error) }
        }
    }

    func answer() async throws -> SDP {
        try await withCheckedThrowingContinuation { done in
            pc.answer(for: Self.plain) { @Sendable sdp, error in Self.finish(done, sdp, error) }
        }
    }

    func setLocal(_ sdp: SDP) async throws {
        try await withCheckedThrowingContinuation { (done: CheckedContinuation<Void, any Error>) in
            pc.setLocalDescription(LKRTCSessionDescription(sdp)) { @Sendable error in Self.finish(done, error) }
        }
    }

    func setRemote(_ sdp: SDP) async throws {
        try await withCheckedThrowingContinuation { (done: CheckedContinuation<Void, any Error>) in
            pc.setRemoteDescription(LKRTCSessionDescription(sdp)) { @Sendable error in Self.finish(done, error) }
        }
    }

    func rollback() async throws { try await setLocal(SDP(kind: .rollback, text: "")) }

    func add(_ candidate: JSON) async {
        guard let text = candidate["candidate"].string, !text.isEmpty else { return }
        let ice = LKRTCIceCandidate(sdp: text, sdpMLineIndex: Int32(candidate["sdpMLineIndex"].int ?? 0),
                                    sdpMid: candidate["sdpMid"].string)
        await withCheckedContinuation { done in
            pc.add(ice) { @Sendable _ in done.resume() }
        }
    }

    func use(ice: [JSON]) {
        let setup = pc.configuration
        setup.iceServers = Self.servers(ice)
        if !pc.setConfiguration(setup) { Logger.calls.error("новый пропуск не принят") }
    }

    func close() {
        show(in: nil)
        onCandidate = nil
        onState = nil
        onVideo = nil
        pc.close()
    }

    nonisolated private static func finish(_ done: CheckedContinuation<SDP, any Error>, _ sdp: LKRTCSessionDescription?,
                                           _ error: (any Error)?) {
        if let sdp { done.resume(returning: SDP(sdp)) } else { done.resume(throwing: error ?? LinkError.empty) }
    }

    nonisolated private static func finish(_ done: CheckedContinuation<Void, any Error>, _ error: (any Error)?) {
        if let error { done.resume(throwing: error) } else { done.resume() }
    }

    // MARK: статистика

    func stats() async -> LinkStats {
        await withCheckedContinuation { done in
            pc.statistics { @Sendable report in done.resume(returning: LinkStats(report)) }
        }
    }

    // MARK: события библиотеки

    nonisolated enum Event: Sendable {
        case candidate(JSON)
        case state(LinkState)
        case video(receiver: String)
    }

    /// Приёмник событий: библиотека зовёт его из своих потоков.
    nonisolated final class Events: NSObject, LKRTCPeerConnectionDelegate, @unchecked Sendable {
        /// Ставится один раз, до первого события.
        var sink: (@Sendable (Event) -> Void)?

        func peerConnection(_ pc: LKRTCPeerConnection, didGenerate candidate: LKRTCIceCandidate) {
            sink?(.candidate(["candidate": .string(candidate.sdp), "sdpMid": candidate.sdpMid.map(JSON.string) ?? .null,
                              "sdpMLineIndex": .number(Double(candidate.sdpMLineIndex))]))
        }

        func peerConnection(_ pc: LKRTCPeerConnection, didChange state: LKRTCPeerConnectionState) {
            sink?(.state(LinkState(state)))
        }

        func peerConnection(_ pc: LKRTCPeerConnection, didAdd receiver: LKRTCRtpReceiver, streams: [LKRTCMediaStream]) {
            if receiver.track?.kind == kLKRTCMediaStreamTrackKindVideo { sink?(.video(receiver: receiver.receiverId)) }
        }

        func peerConnection(_ pc: LKRTCPeerConnection, didChange state: LKRTCSignalingState) {}
        func peerConnection(_ pc: LKRTCPeerConnection, didAdd stream: LKRTCMediaStream) {}
        func peerConnection(_ pc: LKRTCPeerConnection, didRemove stream: LKRTCMediaStream) {}
        func peerConnectionShouldNegotiate(_ pc: LKRTCPeerConnection) {}
        func peerConnection(_ pc: LKRTCPeerConnection, didChange state: LKRTCIceConnectionState) {}
        func peerConnection(_ pc: LKRTCPeerConnection, didChange state: LKRTCIceGatheringState) {}
        func peerConnection(_ pc: LKRTCPeerConnection, didRemove candidates: [LKRTCIceCandidate]) {}
        func peerConnection(_ pc: LKRTCPeerConnection, didOpen channel: LKRTCDataChannel) {}
    }
}

nonisolated enum LinkError: Error { case empty }

nonisolated extension LinkState {
    init(_ state: LKRTCPeerConnectionState) {
        self = switch state {
        case .new: .new
        case .connecting: .connecting
        case .connected: .connected
        case .disconnected: .disconnected
        case .failed: .failed
        case .closed: .closed
        @unknown default: .new
        }
    }
}

nonisolated extension SDP {
    init(_ sdp: LKRTCSessionDescription) {
        let kind: Kind = switch sdp.type {
        case .offer: .offer
        case .answer: .answer
        case .prAnswer: .pranswer
        case .rollback: .rollback
        @unknown default: .offer
        }
        self.init(kind: kind, text: sdp.sdp)
    }
}

nonisolated extension LKRTCSessionDescription {
    convenience init(_ sdp: SDP) {
        let type: LKRTCSdpType = switch sdp.kind {
        case .offer: .offer
        case .answer: .answer
        case .pranswer: .prAnswer
        case .rollback: .rollback
        }
        self.init(type: type, sdp: sdp.text)
    }
}

nonisolated extension LinkStats {
    init(_ report: LKRTCStatisticsReport) {
        let all = report.statistics
        func number(_ row: LKRTCStatistics, _ key: String) -> Double { (row.values[key] as? NSNumber)?.doubleValue ?? 0 }
        func text(_ row: LKRTCStatistics?, _ key: String) -> String { row?.values[key] as? String ?? "" }

        self.init()
        var pair: LKRTCStatistics?
        for row in all.values {
            switch (row.type, text(row, "kind")) {
            case ("inbound-rtp", "audio"):
                received = number(row, "packetsReceived")
                lost = number(row, "packetsLost")
                jitter = number(row, "jitter")
                theirs = number(row, "audioLevel")
            case ("media-source", "audio"): mine = number(row, "audioLevel")
            case ("transport", _): pair = all[text(row, "selectedCandidatePairId")] ?? pair
            default: break
            }
        }
        if let pair {
            let near = all[text(pair, "localCandidateId")], far = all[text(pair, "remoteCandidateId")]
            let ways = [text(near, "candidateType"), text(far, "candidateType")]
            path = "\(ways[0])/\(ways[1]) \(text(near, "protocol"))" + (ways.contains("relay") ? " via TURN" : "")
        }
    }
}
