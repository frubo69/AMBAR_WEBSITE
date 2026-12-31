import CallKit
import UIKit
import os

/// Звонки приложения. Делает то же, что `AmbarCall` в vendor/ambar-call.js, — теми же сообщениями серверу и теми же
/// событиями странице; экран звонка рисует страница, а входящий показывает система.
///
/// Правда о звонке — здесь. Страница может спать в кармане: проснётся — получит полный снимок (`sync`).
final class CallEngine: Calls {
    /// Из чего собран: настоящее, стендовое или подставное.
    struct Parts {
        var media: any Media
        var screen: any CallScreen
        var voice: any Voice
        var sounds: any Sounds
        var pace = CallPace()
        /// Система отказалась показать входящий: спросить самим. true — ответить.
        var ask: (_ name: String, _ isOver: @escaping () -> Bool) async -> Bool? = { _, _ in nil }
    }

    /// То, что живёт только в одном звонке.
    private struct Talk {
        /// Кто звонил, тот и предлагает; при встречных предложениях уступает ответивший.
        var isCaller = false
        var camOk = false
        var camGrant = false
        var isMuted = false
        var isHeld = false
        /// Камеру просили включить. Поднимается она не сразу, и за это время могли передумать.
        var wantsCam = false
        var isCamOn = false
        var isFlipping = false
        var remoteCam = false
        var remoteMic = true
        var quality = ""
        var isRejoining = false
        var safety: [String] = []
        var torch = 0.0
        var diagLines = 0
        /// Набор ушёл серверу, ответа ещё нет.
        var isPlaced = false
        /// Когда позвонили нам и что тогда стояло первым в «недавних».
        var rangAt = ContinuousClock.now
        var recentBefore: JSON = .null
        /// Кандидаты, обогнавшие описание.
        var early: [JSON] = []
        /// Камеру завели, а собеседник о ней ещё не знает.
        var wantsOffer = false
        /// Связь с сервером пропала посреди разговора: ждём её назад.
        var isAdrift = false
        /// Последние наши кандидаты. Какие из них дошли перед обрывом, неизвестно: вернёмся — повторим.
        var candidates: [JSON] = []
        /// Трубку снимали без связи и сняли ещё раз, когда она вернулась.
        var isAcceptedTwice = false
        /// Принятое предложение и наш ответ на него.
        var answered: (offer: String, answer: SDP)?
        var lastStats: LinkStats?
        var iceTriedAt: ContinuousClock.Instant?
    }

    /// Звонок кончился, но прощальный гудок ещё звучит.
    private struct Farewell {
        enum Way { case ours, theirs(CXCallEndedReason), bySystem }
        let call: Call
        let way: Way
        /// Гудок, который ждёт звука.
        var tone: Tone?
        var task: Task<Void, Never>
    }

    private weak var wire: (any Wire)?
    private weak var host: (any CallHost)?
    private let parts: Parts
    private let stage = VideoStage()

    private(set) var call: Call?
    private var talk = Talk()
    private var link: (any Link)?
    private var farewell: Farewell?

    private var me = "", kind = "", target = ""
    private var roster: JSON = [], recent: JSON = []
    private var ice: [JSON] = [["urls": "stun:stun.l.google.com:19302"]]
    private var iceAt: ContinuousClock.Instant?
    private var route: Route?
    private var isSounding = false
    /// Звук включила система: она же и выключит.
    private var isSystemSound = false
    /// Приложение отдало нам звук телефона, и его ещё надо вернуть.
    private var isHosted = false

    /// Набранное, но ещё не ушедшее серверу.
    private var order: Fields?
    /// Наш отбой: пока сервер не показал, что услышал его, повторим при первой же связи.
    private var dismissal: (t: String, fields: Fields)?
    /// Последний звонок, который уже не зазвонит: мы его отклонили или его сняли.
    private var gone = ""
    /// Наборы, которые человек бросил раньше, чем сервер ответил: ответ на них надо погасить.
    private var abandoned = 0
    /// Позвонили друг другу разом: чужой звонок ждёт, чем кончится наш набор.
    private var crossing: Fields?
    /// Звонок сняли не мы: ждём «недавних» — из них видно, пропущенный ли он.
    private var doubtful: (call: Call, recentBefore: JSON, until: ContinuousClock.Instant)?

    private var signals: Task<Void, Never>?
    private var deadline: Task<Void, Never>?
    private var iceRestart: Task<Void, Never>?
    private var watch: Task<Void, Never>?
    private var meter: Task<Void, Never>?
    private var soundCheck: Task<Void, Never>?
    private var awake = UIBackgroundTaskIdentifier.invalid

    init(wire: any Wire, host: any CallHost, parts: Parts) {
        (self.wire, self.host, self.parts) = (wire, host, parts)
        parts.screen.listener = self
        parts.media.camera.onInterruption = { [weak self] in self?.cameraDisturbed(isBack: $0) }
        parts.voice.onRoute = { [weak self] in self?.routed($0) }
        parts.voice.onTrouble = { [weak self] in self?.diag("ios: " + $0) }
    }

    var under: UIView { stage.under }
    var over: UIView { stage.over }
    var isBusy: Bool { call != nil }

    private func emit(_ t: String, _ d: Fields = [:]) { host?.emit(t, .object(d)) }
    private func send(_ t: String, _ d: Fields = [:]) { wire?.send(t, d) }

    /// Строка в журнал сервера: звук на каждом телефоне ведёт себя по-своему, а увидеть его с сервера нельзя.
    private func diag(_ text: String) {
        Logger.calls.notice("\(text, privacy: .public)")
        guard talk.diagLines < 12 else { return }
        talk.diagLines += 1
        send("diag", ["text": .string(String(text.prefix(200)))])
    }

    /// Дело, которое нужно только этому звонку: кончился он — пропало и оно.
    private func isCurrent(_ id: UUID) -> Bool { call?.uuid == id }

    // MARK: сервер

    func server(_ t: String, _ m: Fields) {
        // Пропуск к ретранслятору живёт десять минут и едет с каждым звонком: годится последний.
        if let fresh = m["ice"]?.array, !fresh.isEmpty { (ice, iceAt) = (fresh, .now) }
        let id = m["call"]?.string ?? ""
        let isOurs = !id.isEmpty && id == call?.id

        switch t {
        case "ready": ready(m)
        case "roster":
            roster = m["roster"] ?? []
            emit("roster", ["roster": roster])
        case "recent":
            dismissal = nil                         // «недавние» приходят следом за каждым концом звонка
            recent = m["recent"] ?? []
            emit("recent", ["recent": recent])
            settleDoubt()
        case "team": emit("team", m)
        case "ring": rang(id, m)
        case "calling": calling(id, m)
        case "accepted":
            guard isOurs else { break }
            if let by = m["by"]?.string, !by.isEmpty { call?.peer = by }
            joined(asCaller: true)
        case "joined": if isOurs { joined(asCaller: false) }
        case "back": if isOurs { returned() }
        case "cancel":
            if isOurs, talk.isAcceptedTwice {
                // Снять второй раз нельзя: первый, может быть, и дошёл — пропало «соединяю». Тогда разговор уже наш.
                talk.isAcceptedTwice = false
                send("back", ["call": .string(id)])
            } else if isOurs { cancelled() } else if !id.isEmpty, crossing?["call"]?.string == id { crossing = nil }
        case "failed": refused(m)
        case "end": if isOurs { finish(m["why"]?.string ?? "end", say: m["say"]?.string ?? "") }
        case "camstate": remoteCamera(m["on"]?.isTrue ?? false)
        case "camallow": allowance(m)
        case "camdenied":
            cameraOff()
            emit("camallow", ["on": false, "denied": true])
        case "micstate":
            guard call != nil else { break }
            talk.remoteMic = m["on"]?.isTrue ?? false
            emit("remotemic", ["on": .bool(talk.remoteMic)])
        case "sdp": if isOurs || id.isEmpty, let sdp = SDP(m["data"] ?? .null) { received(sdp) }
        case "ice": if isOurs || id.isEmpty { received(candidate: m["data"] ?? .null) }
        default: break
        }
    }

    private func ready(_ m: Fields) {
        me = m["me"]?.string ?? ""
        kind = m["kind"]?.string ?? ""
        roster = m["roster"] ?? []
        recent = m["recent"] ?? []
        target = m["peer"]?.string ?? ""
        var page = m
        page["ice"] = nil
        page["t"] = nil
        emit("ready", page)
        settleDoubt()
        if let (t, fields) = dismissal {
            dismissal = nil
            send(t, fields)
        }
        place()

        guard let call else { return }
        switch call.phase {
        case .ringing:
            // Пока связи не было, звонок могли и снять: тогда он уже стоит первым в «недавних».
            if hasEnded(call, since: talk.recentBefore) { return cancelled() }
            keepRinging()
        case .answering:
            talk.isAcceptedTwice = true
            send("accept", ["call": .string(call.id)])
        case .talking:
            // Соединение новое, разговор прежний: просим вернуть его нам.
            adrift()
            link?.use(ice: ice)
            send("back", ["call": .string(call.id)])
        case .dialing, .calling: break
        }
    }

    func wireWentDown() {
        switch call?.phase {
        case .talking: adrift()
        case .calling: finish("link")               // сервер закрыл его в ту же секунду
        case .ringing, .answering: wait(parts.pace.ringWithoutWire) { $0.finish("link") }
        case .dialing:
            if talk.isPlaced { failed("link") }     // набор ушёл, а ответ уже не придёт
        case nil: break
        }
        abandoned = 0
        crossing = nil
        emit("offline")
    }

    /// Вышли из дома, вайфай сменился сотовой: соединение умерло, а голос идёт мимо сервера и может жить дальше.
    /// Обрыв за обрывом срока не продлевает.
    private func adrift() {
        guard !talk.isAdrift else { return }
        talk.isAdrift = true
        wait(parts.pace.talkWithoutWire) { $0.finish("link") }
    }

    /// Разговор продолжается на новом соединении. Пропавшие предложения собеседника сервер пришлёт сам; наши
    /// предложения и ответы на них он не хранит — делаем одно свежее.
    private func returned() {
        if call?.phase == .answering { return joined(asCaller: false) }
        guard talk.isAdrift, let link else { return }
        talk.isAdrift = false
        settled()
        for candidate in talk.candidates { send("ice", ["data": candidate]) }
        send("camstate", ["on": .bool(parts.media.camera.isLive)])
        send("micstate", ["on": .bool(link.isMicOn)])
        signal { engine in
            if link.state == .connected, link.isStable { return try await engine.offerCamera(over: link) }
            try await engine.propose(over: link, restart: link.state != .connected)
        }
    }

    // MARK: входящий

    private func rang(_ id: String, _ m: Fields) {
        guard !id.isEmpty, id != gone else { return }
        if let call {
            // Набираем сами — чужой подождёт. Остальное — тот же звонок: связь пропадала, и сервер о нём напомнил.
            if call.phase == .dialing { crossing = m }
            return
        }
        settleFarewell()
        var call = Call(direction: .incoming, phase: .ringing, peer: m["frm"]?.string ?? "")
        call.id = id
        call.order = m["order"]?.string ?? ""
        call.kind = m["kind"]?.string ?? ""
        call.video = m["video"]?.isTrue ?? false
        self.call = call
        talk = Talk()
        talk.recentBefore = recent.array?.first ?? .null
        keepRinging()
        stayAwake(true)
        emit("ring", call.fields)
        Task { await present(call) }
    }

    /// Дольше сервер не звонит. Его отбой мог и не дойти.
    private func keepRinging() {
        wait(max(.zero, parts.pace.ringLife - (.now - talk.rangAt))) { $0.cancelled() }
    }

    private func present(_ call: Call) async {
        self.call?.bySystem = true
        if await parts.screen.ring(call.uuid, name: call.peer, video: call.video) {
            if isCurrent(call.uuid) { send("ringing", ["call": .string(call.id)]) }
            return
        }
        // Система не показала. Подтверждать серверу нечего: через четыре секунды он позовёт ещё и ботом.
        guard isCurrent(call.uuid) else { return }
        self.call?.bySystem = false
        guard host?.isOnScreen == true else { return }
        let id = call.uuid
        let answer = await parts.ask(call.peer) { [weak self] in self?.call?.uuid != id || self?.call?.phase != .ringing }
        guard isCurrent(id), self.call?.phase == .ringing, let answer else { return }
        if answer {
            await screenAnswered(id)
            if isCurrent(id) { soundOn(bySystem: false) }
        } else {
            decline("")
        }
    }

    private func decline(_ say: String, way: Farewell.Way = .ours) {
        guard let call, call.phase == .ringing else { return }
        dismiss("reject", ["call": .string(call.id), "say": .string(say)])
        finish("declined", way: way)
    }

    /// Звонок сняли: передумали, не дождались или взяли на другом устройстве — сервер не говорит, что именно.
    private func cancelled() {
        guard let call else { return }
        gone = call.id
        if call.phase == .ringing { doubtful = (call, talk.recentBefore, .now + parts.pace.missedNews) }
        finish("cancel")
        settleDoubt()
    }

    /// Этот входящий уже в «недавних»: первым там стоит новая запись о звонке от того же человека.
    private func hasEnded(_ call: Call, since before: JSON) -> Bool {
        guard let last = recent.array?.first, last != before else { return false }
        return last["dir"] == "in" && last["who"].string == call.peer
    }

    /// Пропущенный — тот, на который не ответили нигде. Взяли на другом устройстве — новой записи нет, отклонили там
    /// же — она о другом.
    private func settleDoubt() {
        guard let (call, before, until) = doubtful else { return }
        guard ContinuousClock.now < until else { return doubtful = nil }
        guard hasEnded(call, since: before) else { return }
        doubtful = nil
        let outcome = recent.array?.first?["outcome"].string
        if outcome == "no_answer" || outcome == "cancelled" { host?.missed(call: call.id, name: call.peer, at: Date()) }
    }

    // MARK: исходящий

    private func dial(to key: String, order: String, video: Bool) {
        guard call == nil else { return emit("failed", ["why": "busy", "peer": "", "keep": true]) }
        settleFarewell()
        let key = key.isEmpty ? target : key
        var call = Call(direction: .outgoing, phase: .dialing, peer: name(of: key))
        call.video = video
        self.call = call
        talk = Talk()
        Task { await begin(call.uuid, to: key, order: order) }
    }

    private func begin(_ id: UUID, to key: String, order: String) async {
        guard await micReady() else {
            guard isCurrent(id) else { return }
            drop()
            return emit("nomic", ["why": "NotAllowedError"])
        }
        guard isCurrent(id) else { return }
        if call?.video == true, !(await camReady()) {
            guard isCurrent(id) else { return }
            call?.video = false
            emit("novideo")
        }
        guard isCurrent(id), let video = call?.video else { return }
        // Камера и сервер друг друга не ждут: пока у собеседника звонит, она уже горит.
        if video { Task { await cameraOn(.user) } }
        borrowSound()
        await parts.voice.begin(video: video)
        guard isCurrent(id), let call else { return }

        self.call?.bySystem = true
        let isShown = await parts.screen.dial(id, name: call.peer, video: video)
        guard isCurrent(id) else { return }
        if isShown {
            expectSound()
        } else {
            self.call?.bySystem = false
            soundOn(bySystem: false)
        }
        parts.sounds.loop(.ringback)
        self.order = ["to": .string(key), "order": .string(String(order.prefix(32))), "video": .bool(video)]
        wait(parts.pace.wireWait) { $0.failed("link") }
        place()
    }

    /// Отдать набор серверу, как только есть кому и прежний брошенный набор уже погашен.
    private func place() {
        guard call?.phase == .dialing, let order, wire?.isUp == true, abandoned == 0 else { return }
        self.order = nil
        talk.isPlaced = true
        send("call", order)
        wait(parts.pace.replyWait) { $0.failed("link") }
    }

    private func calling(_ id: String, _ m: Fields) {
        if abandoned > 0 {
            abandoned -= 1
            send("bye", ["call": .string(id)])
            return place()
        }
        guard call?.phase == .dialing else { return }
        settled()
        crossing = nil
        call?.phase = .calling
        call?.id = id
        call?.note = m["note"]?.string ?? ""
        if let to = m["to"]?.string, !to.isEmpty, to != call?.peer {
            call?.peer = to
            if let call { parts.screen.rename(call.uuid, to, video: call.video) }
        }
        guard let call else { return }
        parts.screen.connecting(call.uuid)
        parts.sounds.loop(.ringback)
        emit("calling", call.fields)
    }

    /// Сервер отказал: занят, не в сети, нельзя.
    private func refused(_ m: Fields) {
        let why = m["why"]?.string ?? ""
        if abandoned > 0 {
            abandoned -= 1
            return place()
        }
        guard let call else { return emit("failed", ["why": .string(why), "peer": m["peer"] ?? ""]) }
        switch call.phase {
        case .dialing, .calling: failed(why, peer: m["peer"]?.string ?? "")
        case .ringing, .answering, .talking:
            emit("failed", ["why": .string(why), "peer": m["peer"] ?? "", "keep": true])
        }
    }

    private func failed(_ why: String, peer: String = "") {
        guard let call else { return }
        cameraOff()
        drop()
        leave(call, tone: why == "busy_them" ? .busy : .fail, way: .theirs(why == "busy_them" ? .unanswered : .failed))
        emit("failed", ["why": .string(why), "peer": .string(peer), "id": .string(call.id)])
        if let ring = crossing {
            crossing = nil
            server("ring", ring)
        }
    }

    private func name(of key: String) -> String {
        for person in roster.array ?? [] where person["key"].string == key {
            if let name = person["name"].string, !name.isEmpty { return name }
        }
        for past in recent.array ?? [] where past["key"].string == key {
            if let name = past["who"].string, !name.isEmpty { return name }
        }
        return "AMBAR"
    }

    // MARK: разговор

    private func joined(asCaller isCaller: Bool) {
        guard var call, call.phase != .talking else { return }
        settled()
        call.phase = .talking
        call.since = Date()
        self.call = call
        talk.isCaller = isCaller
        parts.sounds.stop()
        if isCaller { parts.screen.connected(call.uuid) }
        parts.voice.talking(true)
        emit("talking", call.fields)
        if talk.isMuted { emit("muted", ["on": true]) }
        connect()
        measure()
        refreshPicture()
    }

    private func connect() {
        guard let link = parts.media.link(ice: ice) else {
            diag("ios: соединение не создано")
            return hangUp()
        }
        self.link = link
        link.onCandidate = { [weak self] in self?.found(candidate: $0) }
        link.onState = { [weak self] in self?.linked($0) }
        link.onVideo = { [weak self] in self?.refreshPicture() }

        // Не дали микрофон — собеседника всё равно должно быть слышно.
        let hasMic = parts.media.micAllowed != false
        link.open(mic: hasMic)
        link.isMicOn = !talk.isMuted && !talk.isHeld
        if parts.media.camera.isOn { talk.wantsOffer = link.send(parts.media.camera) }
        diag("ios: \(hasMic ? "mic" : "no mic"), \(route?.current.kind.rawValue ?? "sound off"), \(host?.isOnScreen == true ? "screen" : "pocket")")

        watchQuality()
        // Есть ли у нас картинка и голос, собеседник знает с первой секунды.
        send("camstate", ["on": .bool(parts.media.camera.isLive)])
        send("micstate", ["on": .bool(link.isMicOn)])
        if talk.isCaller { signal { try await $0.propose(over: link) } }
    }

    /// Разрыв в тоннеле или в лифте — не повод класть трубку: даём связи собраться заново.
    private func linked(_ state: LinkState) {
        guard call != nil else { return }
        emit("net", ["state": .string(state.rawValue)])
        switch state {
        case .connected:
            iceRestart?.cancel()
            showSafety()
            quality("good")
            rejoining(false)
            reportPath()
        case .disconnected:
            quality("bad")
            rejoining(true)
            iceRestart?.cancel()
            iceRestart = after(parts.pace.iceRestart) { $0.restartIce() }
        case .failed:
            quality("bad")
            rejoining(true)
            restartIce()
        case .new, .connecting, .closed: break
        }
    }

    private func rejoining(_ on: Bool) {
        guard on != talk.isRejoining else { return }
        talk.isRejoining = on
        if on { parts.sounds.loop(.rejoin) } else { _ = parts.sounds.once(.back) }
        emit("rejoining", ["on": .bool(on)])
    }

    private func quality(_ quality: String) {
        guard quality != talk.quality else { return }
        talk.quality = quality
        emit("quality", ["quality": .string(quality)])
    }

    private func showSafety() {
        guard let (mine, theirs) = link?.fingerprints else { return }
        let emoji = Safety.emoji(mine, theirs)
        guard emoji != talk.safety else { return }
        talk.safety = emoji
        emit("safety", ["emoji": .array(emoji.map(JSON.string))])
    }

    /// Каким путём пошёл звук — в журнал: «они меня не слышат» разбирают по записи, а не по догадкам.
    private func reportPath() {
        guard let link, let id = call?.uuid else { return }
        Task {
            let stats = await link.stats()
            if isCurrent(id), !stats.path.isEmpty { diag("path " + stats.path) }
        }
    }

    // MARK: переговоры

    /// Описания обрабатываются строго по одному: следующее ждёт, пока прежнее принято.
    private func signal(_ work: @escaping (CallEngine) async throws -> Void) {
        guard let id = call?.uuid else { return }
        let before = signals
        signals = Task { [weak self] in
            await before?.value
            guard let self, isCurrent(id) else { return }
            do { try await work(self) } catch {
                if isCurrent(id) { diag("ios: переговоры: \((error as NSError).localizedDescription)") }
            }
        }
    }

    private func propose(over link: any Link, restart: Bool = false) async throws {
        let offer = try await link.offer(restart: restart)
        guard link === self.link else { return }
        // Пересборка начинает поиск путей сначала: прежние кандидаты к ней не относятся.
        if restart { talk.candidates = [] }
        try await link.setLocal(offer)
        if link === self.link { send("sdp", ["data": offer.json]) }
    }

    private func found(candidate: JSON) {
        talk.candidates.append(candidate)
        if talk.candidates.count > 64 { talk.candidates.removeFirst() }
        send("ice", ["data": candidate])
    }

    private func received(_ sdp: SDP) {
        guard let link else { return }
        signal { engine in
            if sdp.kind == .offer {
                if !link.isStable {
                    // Оба заговорили разом. Звонящий стоит на своём, ответивший откатывает своё и слушает.
                    if engine.talk.isCaller { return }
                    try await link.rollback()
                    engine.talk.wantsOffer = true
                }
                if let done = engine.talk.answered, done.offer == sdp.text {
                    // Сервер повторяет предложение, на которое не видел ответа: наш пропал вместе со связью.
                    engine.send("sdp", ["data": done.answer.json])
                    return try await engine.offerCamera(over: link)
                }
            } else if link.isStable {
                return                              // ответ на то, о чём уже договорились
            }
            try await link.setRemote(sdp)
            guard engine.link === link else { return }
            let early = engine.talk.early
            engine.talk.early = []
            for candidate in early { await link.add(candidate) }
            if sdp.kind == .offer {
                let answer = try await link.answer()
                try await link.setLocal(answer)
                guard engine.link === link else { return }
                engine.talk.answered = (sdp.text, answer)
                engine.send("sdp", ["data": answer.json])
            }
            engine.showSafetyIfReady()
            try await engine.offerCamera(over: link)
        }
    }

    private func showSafetyIfReady() {
        if talk.safety.isEmpty, link?.state == .connected { showSafety() }
    }

    /// В той же очереди, что и описания: кандидат к новому описанию не должен попасть к прежнему.
    private func received(candidate: JSON) {
        guard let link else { return }
        signal { engine in
            if link.hasRemote { await link.add(candidate) } else { engine.talk.early.append(candidate) }
        }
    }

    /// Договориться о камере, для которой в соединении не было места. Посреди чужого обмена нельзя — тогда сразу после.
    private func offerCamera(over link: any Link) async throws {
        guard talk.wantsOffer, !talk.isAdrift, link === self.link, link.isStable, link.hasRemote else { return }
        talk.wantsOffer = false
        if link.hasUnsettledCamera { try await propose(over: link) }
    }

    /// Та же сессия, новые пути. Предлагает только звонивший — иначе предложения столкнутся. Без связи с сервером
    /// предлагать некому: пересоберём, когда вернёмся.
    private func restartIce() {
        guard let link, talk.isCaller, !talk.isAdrift, link.state != .connected else { return }
        signal { engine in
            guard !engine.talk.isAdrift, link.state != .connected else { return }
            try await engine.propose(over: link, restart: true)
        }
    }

    // MARK: качество и громкость

    private func watchQuality() {
        watch?.cancel()
        watch = every(parts.pace.stats) { await $0.checkQuality() }
    }

    private func checkQuality() async {
        guard let link else { return }
        await refreshIce(of: link)
        let now = await link.stats()
        guard link === self.link, let received = now.received else { return }
        let before = talk.lastStats
        talk.lastStats = now
        guard let before, let had = before.received else { return }
        let came = received - had, lost = now.lost - before.lost
        guard came > 0 else { return quality("bad") }           // тишина в трубке
        let loss = lost / (lost + came)
        quality(loss > 0.12 || now.jitter > 0.12 ? "bad" : loss > 0.03 || now.jitter > 0.05 ? "weak" : "good")
    }

    /// Пропуск к ретранслятору живёт десять минут, разговор — дольше. По просроченному связь на сотовой не пересобрать,
    /// а просить новый, когда она уже пропала, поздно.
    private func refreshIce(of link: any Link) async {
        let now = ContinuousClock.now
        if let iceAt, now - iceAt < parts.pace.iceStale { return }
        if let tried = talk.iceTriedAt, now - tried < parts.pace.iceRetry { return }
        talk.iceTriedAt = now
        guard let fresh = try? await wire?.get("/api/call/ice")["ice"].array, !fresh.isEmpty else { return }
        (ice, iceAt) = (fresh, .now)
        guard link === self.link else { return }
        link.use(ice: fresh)
        Logger.calls.notice("пропуск к ретранслятору обновлён")
    }

    private func measure() {
        meter?.cancel()
        meter = every(parts.pace.levels) { engine in
            guard engine.host?.isOnScreen == true, let link = engine.link else { return }
            let stats = await link.stats()
            guard link === engine.link else { return }
            engine.emit("levels", ["me": .number(stats.mine), "peer": .number(stats.theirs)])
        }
    }

    // MARK: микрофон

    private func mute(_ on: Bool, bySystem: Bool) {
        guard let call, talk.isMuted != on else { return }
        talk.isMuted = on
        applyMic()
        if bySystem { emit("muted", ["on": .bool(on)]) } else { parts.screen.mute(call.uuid, on) }
    }

    private func applyMic() {
        let on = !talk.isMuted && !talk.isHeld
        link?.isMicOn = on
        if link != nil { send("micstate", ["on": .bool(on)]) }
    }

    private func micReady() async -> Bool {
        if let allowed = parts.media.micAllowed { return allowed }
        return await parts.media.askMic()
    }

    private func camReady() async -> Bool {
        if let allowed = parts.media.camAllowed { return allowed }
        return await parts.media.askCam()
    }

    private func warm() async {
        let mic = await micReady()
        _ = await camReady()
        if mic { emit("mic", ["ok": true]) } else { emit("nomic", ["why": "NotAllowedError"]) }
    }

    // MARK: камера

    private func cameraOn(_ facing: Facing? = nil) async {
        guard let id = call?.uuid else { return }
        let camera = parts.media.camera
        talk.wantsCam = true
        guard await camReady() else { return cameraFailed(in: id) }
        guard isCurrent(id), talk.wantsCam else { return }
        do { try await camera.start(facing ?? camera.facing) } catch {
            Logger.calls.error("камера не включилась: \((error as NSError).code)")
            return cameraFailed(in: id)
        }
        guard isCurrent(id), talk.wantsCam else {
            // Выключили, запретили или положили трубку. А новому звонку она может быть уже нужна.
            if !talk.wantsCam { camera.stop() }
            return
        }
        if let link, link.send(camera) {
            talk.wantsOffer = true
            signal { try await $0.offerCamera(over: link) }
        }
        call?.video = true
        reportCamera(on: camera.isLive)
    }

    private func cameraFailed(in id: UUID) {
        guard isCurrent(id), talk.wantsCam else { return }
        talk.wantsCam = false
        emit("novideo")
    }

    private func cameraOff() {
        let camera = parts.media.camera
        guard talk.wantsCam || talk.isCamOn || camera.isOn else { return }
        talk.wantsCam = false
        camera.stop()
        _ = link?.send(nil)
        reportCamera(on: false)
    }

    private func reportCamera(on: Bool) {
        talk.isCamOn = on
        talk.torch = 0
        // Собеседнику — словами: по замолчавшей дорожке он бы увидел только замерший кадр.
        send("camstate", ["on": .bool(on)])
        emit("cam", ["on": .bool(on), "facing": .string(parts.media.camera.facing.rawValue)])
        refreshPicture()
    }

    /// Система остановила съёмку (телефон в кармане, другой звонок) или вернула её.
    private func cameraDisturbed(isBack: Bool) {
        guard call != nil, !talk.isFlipping, talk.isCamOn != isBack else { return }
        reportCamera(on: isBack)
    }

    private func flip() async {
        let camera = parts.media.camera
        guard let id = call?.uuid, talk.isCamOn, !talk.isFlipping else { return }
        talk.isFlipping = true
        talk.torch = 0
        do { try await camera.start(camera.facing.other) } catch {
            Logger.calls.error("камера не повернулась: \((error as NSError).code)")
        }
        guard isCurrent(id) else { return }
        talk.isFlipping = false
        if talk.wantsCam { reportCamera(on: camera.isLive) }
    }

    private func remoteCamera(_ on: Bool) {
        guard call != nil else { return }
        talk.remoteCam = on
        if on { call?.video = true }
        emit("remotecam", ["on": .bool(on)])
        refreshPicture()
    }

    private func allowance(_ m: Fields) {
        guard call != nil else { return }
        let on = m["on"]?.isTrue ?? false, own = m["own"]?.isTrue ?? false, force = m["force"]?.isTrue ?? false
        if let grant = m["grant"] { talk.camGrant = grant.isTrue }
        if !own {
            talk.camOk = on
            if !on { cameraOff() } else if force, !talk.isCamOn { Task { await cameraOn() } }
        }
        emit("camallow", ["on": .bool(on), "own": .bool(own), "grant": .bool(talk.camGrant), "force": .bool(force)])
    }

    /// Кадры, экран и звук — по тому, у кого сейчас горит камера.
    private func refreshPicture() {
        let isTalking = call?.phase == .talking
        let mine = call != nil && talk.isCamOn, theirs = isTalking && talk.remoteCam
        show(mine, stage.local) { parts.media.camera.show(in: $0) }
        show(theirs, stage.peer) { link?.show(in: $0) }
        // Экран не гаснет, пока на нём видео; в голосовом его гасит датчик у уха.
        UIApplication.shared.isIdleTimerDisabled = mine || theirs
        if call != nil { parts.voice.video(mine || theirs) }
    }

    private func show(_ on: Bool, _ pane: VideoPane, _ connect: (VideoPane?) -> Void) {
        if on != (pane.canvas != nil) { connect(on ? pane : nil) }
    }

    // MARK: конец

    /// Трубку положили мы.
    private func hangUp(way: Farewell.Way = .ours) {
        guard let call else { return }
        switch call.phase {
        case .ringing: return decline("", way: way)
        case .dialing:
            // Сервер о звонке ещё не ответил: ответит — погасим.
            if talk.isPlaced { abandoned += 1 }
        case .calling, .answering, .talking: dismiss("bye", ["call": .string(call.id)])
        }
        finish("hangup", way: way)
    }

    /// Отбой обязан дойти: пропади он вместе со связью, собеседник ещё двадцать секунд слушал бы тишину.
    private func dismiss(_ t: String, _ fields: Fields) {
        gone = fields["call"]?.string ?? ""
        dismissal = (t, fields)
        send(t, fields)
    }

    private func finish(_ why: String, say: String = "", way: Farewell.Way? = nil) {
        guard let call else { return }
        let tone: Tone? = switch why {
        case "hangup", "end": .bye
        case "no_answer", "rejected": .fail
        default: nil
        }
        let reason: CXCallEndedReason = switch why {
        case "no_answer": .unanswered
        case "link": .failed
        default: .remoteEnded
        }
        cameraOff()
        drop()
        leave(call, tone: tone, way: way ?? .theirs(reason))
        emit("ended", ["why": .string(why), "say": .string(say), "id": .string(call.id)])
    }

    /// Забыть звонок: соединение, сроки, счётчики.
    private func drop() {
        for task in [signals, deadline, iceRestart, watch, meter, soundCheck] { task?.cancel() }
        (signals, deadline, iceRestart, watch, meter, soundCheck) = (nil, nil, nil, nil, nil, nil)
        link?.close()
        link = nil
        call = nil
        order = nil
        talk = Talk()
        refreshPicture()
        stage.clear()
        parts.voice.talking(false)
    }

    /// Прощальный гудок звучит, пока звук ещё наш, — системе о конце говорим после него.
    private func leave(_ call: Call, tone: Tone?, way: Farewell.Way) {
        stayAwake(true)
        parts.sounds.stop()
        // «Занято» приходит раньше, чем система включит звук: гудок подождёт его.
        let isEarly = call.phase == .dialing && !isSounding && (tone == .busy || tone == .fail)
        let length = isEarly ? parts.pace.soundBySystem : tone.map(parts.sounds.once) ?? .zero
        farewell = Farewell(call: call, way: way, tone: isEarly ? tone : nil, task: settling(call.uuid, after: length))
        if length == .zero { settleFarewell() }
    }

    private func settling(_ id: UUID, after length: Duration) -> Task<Void, Never> {
        Task { [weak self] in
            if length > .zero { try? await Task.sleep(for: length) }
            if !Task.isCancelled { self?.settleFarewell(of: id) }
        }
    }

    /// Договорить прежний звонок сейчас же: начинается новый.
    private func settleFarewell(of id: UUID? = nil) {
        guard let farewell, id == nil || farewell.call.uuid == id else { return }
        self.farewell = nil
        farewell.task.cancel()
        parts.sounds.stop()
        switch farewell.way {
        case .ours: parts.screen.hangUp(farewell.call.uuid)
        case .theirs(let reason): parts.screen.ended(farewell.call.uuid, reason)
        case .bySystem: break
        }
        // Что включила система, она и выключит. Забудет — выключим мы.
        if isSystemSound { soundCheck = after(parts.pace.soundBySystem) { $0.release() } } else { release() }
    }

    // MARK: звук

    /// Приложение уступает звук телефона звонку.
    private func borrowSound() {
        guard !isHosted else { return }
        isHosted = true
        host?.callBegan()
    }

    private func soundOn(bySystem: Bool) {
        soundCheck?.cancel()
        if bySystem, isSounding, !isSystemSound { diag("ios: система включила звук позже нас") }
        isSounding = true
        if bySystem {
            isSystemSound = true
            parts.voice.activated()
        } else {
            parts.voice.activate()
        }
        parts.sounds.isOn = true
        if let late = farewell, let tone = late.tone {
            late.task.cancel()
            farewell?.tone = nil
            farewell?.task = settling(late.call.uuid, after: parts.sounds.once(tone))
        }
        guard call == nil, farewell == nil else { return }
        // Включила для звонка, который уже кончился. Должна сама и выключить, и тишина до тех пор не нужна.
        borrowSound()
        soundCheck = after(parts.pace.soundBySystem) { $0.release() }
    }

    /// Действие система приняла — теперь должна включить звук. В кармане приложение живёт на тишине, звук телефона уже
    /// включён, и второй раз система его порой не включает: тогда разговор идёт, а не слышно ничего.
    private func expectSound() {
        guard let call, call.bySystem, call.phase != .ringing, !isSounding else { return }
        soundCheck?.cancel()
        soundCheck = after(parts.pace.soundBySystem) { engine in
            guard !engine.isSounding, !engine.talk.isHeld else { return }
            engine.diag("ios: звук включили сами")
            engine.soundOn(bySystem: false)
        }
    }

    /// Звук звонку больше не нужен: выключен, кем бы ни был включён, и в кармане снова тишина.
    private func release() {
        guard call == nil else { return }
        soundCheck?.cancel()
        (isSounding, isSystemSound, route) = (false, false, nil)
        parts.sounds.isOn = false
        Task {
            guard call == nil else { return }
            if isHosted {
                await parts.voice.end()
                guard call == nil, isHosted else { return }
                isHosted = false
                host?.callEnded()
            }
            stayAwake(false)
        }
    }

    private func routed(_ route: Route) {
        self.route = route
        if call != nil { emit("route", route.fields) }
    }

    /// Система не должна усыпить приложение, пока звонит и пока звонок в кармане сменяется тишиной: уснёт — ни
    /// позвонить, ни написать на этот телефон будет нельзя.
    private func stayAwake(_ on: Bool) {
        let app = UIApplication.shared
        if on, awake == .invalid {
            awake = app.beginBackgroundTask(withName: "call") { [weak self] in self?.stayAwake(false) }
        } else if !on, awake != .invalid {
            app.endBackgroundTask(awake)
            awake = .invalid
        }
    }

    // MARK: сроки

    /// Чего ждём от сервера или от человека. Срок один: следующий шаг звонка отменяет прежний.
    private func wait(_ time: Duration, _ work: @escaping (CallEngine) -> Void) {
        deadline?.cancel()
        deadline = after(time, work)
    }

    /// Дождались.
    private func settled() {
        deadline?.cancel()
        deadline = nil
    }

    private func after(_ time: Duration, _ work: @escaping (CallEngine) -> Void) -> Task<Void, Never> {
        Task { [weak self] in
            guard (try? await Task.sleep(for: time)) != nil, let self else { return }
            work(self)
        }
    }

    private func every(_ time: Duration, _ work: @escaping (CallEngine) async -> Void) -> Task<Void, Never> {
        Task { [weak self] in
            while (try? await Task.sleep(for: time)) != nil, let self { await work(self) }
        }
    }
}

// MARK: - страница

extension CallEngine {
    func page(_ op: String, _ f: Fields) {
        let on = f["on"]?.isTrue ?? false
        switch op {
        case "connect":
            host?.engage(as: f["as"]?.string ?? "")
            sync()
            _ = after(.seconds(1)) { $0.parts.media.warmUp() }
        case "close":
            hangUp()
            settleFarewell()
            host?.disengage()
        case "sync": sync()
        case "dial": dial(to: f["to"]?.string ?? "", order: f["order"]?.string ?? "", video: f["video"]?.isTrue ?? false)
        case "accept": if let call, call.phase == .ringing { accept(call) }
        case "reject": decline(f["say"]?.string ?? "")
        case "hangup": hangUp()
        case "mute": mute(on, bySystem: false)
        case "camera": camera(on)
        case "flip": Task { await flip() }
        case "torch":
            talk.torch = max(0, min(1, f["level"]?.double ?? 0))
            parts.media.camera.torch(talk.torch)
        case "allowCam": send("camallow", ["on": .bool(on), "force": .bool(f["force"]?.isTrue ?? false)])
        case "route": parts.voice.choose(f["id"]?.string)
        case "warm": Task { await warm() }
        case "layout": stage.layout(f)
        default: Logger.calls.error("страница просит незнакомое: \(op, privacy: .public)")
        }
    }

    private func accept(_ call: Call) {
        if call.bySystem { return parts.screen.answer(call.uuid) }
        Task {
            await screenAnswered(call.uuid)
            if isCurrent(call.uuid) { soundOn(bySystem: false) }
        }
    }

    private func camera(_ on: Bool) {
        guard call != nil else { return }
        if !on { return cameraOff() }
        guard talk.camOk else { return emit("camallow", ["on": false, "need": true]) }
        if talk.isCamOn {
            return emit("cam", ["on": true, "facing": .string(parts.media.camera.facing.rawValue)])
        }
        Task { await cameraOn() }
    }

    func sync() {
        var shown: JSON = .null
        if let call, let state = call.stateForPage {
            var fields = call.fields
            fields["state"] = .string(state)
            shown = .object(fields)
        }
        emit("sync", [
            "me": .string(me), "kind": .string(kind), "peer": .string(target), "roster": roster, "recent": recent,
            "ready": .bool(wire?.isUp ?? false), "micOk": .bool(parts.media.micAllowed == true),
            "camPerm": .bool(parts.media.camAllowed == true), "call": shown,
            "cam": .bool(talk.isCamOn), "facing": .string(parts.media.camera.facing.rawValue), "muted": .bool(talk.isMuted),
            "remoteCam": .bool(talk.remoteCam), "remoteMic": .bool(talk.remoteMic),
            "camOk": .bool(talk.camOk), "camGrant": .bool(talk.camGrant), "quality": .string(talk.quality),
            "rejoin": .bool(talk.isRejoining), "safety": talk.safety.isEmpty ? .null : .array(talk.safety.map(JSON.string)),
            "torch": .number(talk.torch), "route": route.map { .object($0.fields) } ?? .null,
        ])
    }

    var state: JSON {
        ["phase": call.map { .string($0.phase.rawValue) } ?? .null, "call": call.map { .object($0.fields) } ?? .null,
         "bySystem": .bool(call?.bySystem ?? false), "link": link.map { .string($0.state.rawValue) } ?? .null,
         "sound": .bool(isSounding), "soundBySystem": .bool(isSystemSound), "adrift": .bool(talk.isAdrift), "cam": .bool(talk.isCamOn), "facing": .string(parts.media.camera.facing.rawValue),
         "muted": .bool(talk.isMuted), "held": .bool(talk.isHeld), "remoteCam": .bool(talk.remoteCam),
         "remoteMic": .bool(talk.remoteMic), "quality": .string(talk.quality), "rejoin": .bool(talk.isRejoining),
         "safety": .array(talk.safety.map(JSON.string)), "route": route.map { .object($0.fields) } ?? .null, "torch": .number(talk.torch),
         "farewell": .bool(farewell != nil), "abandoned": .number(Double(abandoned)), "awake": .bool(awake != .invalid)]
    }
}

// MARK: - системный экран

extension CallEngine: CallScreenListener {
    func screenAnswered(_ id: UUID) async {
        guard let call, call.uuid == id, call.phase == .ringing else { return }
        self.call?.phase = .answering
        stayAwake(true)                             // звонило дольше отсрочки — нужна новая: тишина сейчас умолкнет
        send("accept", ["call": .string(call.id)])
        wait(wire?.isUp == true ? parts.pace.replyWait : parts.pace.ringWithoutWire) { $0.finish("link") }
        if call.video { Task { await cameraOn(.user) } }
        borrowSound()
        await parts.voice.begin(video: call.video)
        if isCurrent(id) { expectSound() }
    }

    func screenEnded(_ id: UUID) async {
        if isCurrent(id) { hangUp(way: .bySystem) }
        if let farewell, farewell.call.uuid == id { await farewell.task.value }
    }

    func screenMuted(_ id: UUID, _ on: Bool) {
        if isCurrent(id) { mute(on, bySystem: true) }
    }

    /// Человек взял другой звонок, сотовый; наш ждёт. Собеседник видит, что его не слышат.
    func screenHeld(_ id: UUID, _ on: Bool) {
        guard isCurrent(id), talk.isHeld != on else { return }
        talk.isHeld = on
        parts.voice.hold(on)
        applyMic()
        if !on { expectSound() }
    }

    func screenSound(_ on: Bool) {
        if on { return soundOn(bySystem: true) }
        guard isSounding else { return }
        (isSounding, isSystemSound) = (false, false)
        parts.sounds.isOn = false
        parts.voice.deactivated()
        // Посреди звонка звук забирает сотовый. Кончится он — вернёт система, а промолчит — мы.
        if call == nil { release() } else { expectSound() }
    }

    func screenReset() {
        call?.bySystem = false
        isSystemSound = false
        hangUp(way: .bySystem)
        settleFarewell()
        release()
    }
}
