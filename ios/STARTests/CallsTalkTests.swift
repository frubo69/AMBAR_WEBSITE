import Foundation
import Testing
@testable import STAR

/// Камера: горит только в разговоре, только по просьбе, и собеседник всегда знает правду.
@MainActor struct CallsCameraTests {
    @Test func `включили в голосовом — место для неё предлагаем заново`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        try await rig.connected()
        try rig.link.hasUnsettledCamera = true
        rig.wire.sent = []
        rig.engine.page("camera", ["on": true])
        try await rig.until("предложение") { rig.wire.said("sdp") == 1 }
        #expect(rig.wire.all("camstate") == [["t": "camstate", "on": true]])
        #expect(rig.host.last("cam") == ["on": true, "facing": "user"])
        #expect(rig.wire.first("sdp")["data"]["type"] == "offer")
    }

    @Test func `место уже есть — договариваться не о чем`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        try await rig.connected()
        rig.wire.sent = []
        rig.engine.page("camera", ["on": true])
        try await rig.until("камера горит") { rig.wire.said("camstate") == 1 }
        try await rig.quiet()
        #expect(rig.wire.said("sdp") == 0)
    }

    @Test func `включили посреди чужих переговоров — предлагаем сразу после них`() async throws {
        let rig = CallsRig()
        try await rig.called()                                  // наше предложение ещё ждёт ответа
        let link = try rig.link
        link.hasUnsettledCamera = true
        rig.engine.page("camera", ["on": true])
        try await rig.until("камера горит") { rig.media.lens.isLive }
        try await rig.quiet()
        #expect(rig.wire.said("sdp") == 1)
        rig.server("sdp", ["call": "c1", "data": CallsRig.sdp("answer", "ответ")])
        try await rig.until("второе предложение") { rig.wire.said("sdp") == 2 }
    }

    @Test func `передумали, пока поднималась, — не загорается`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        rig.media.lens.delay = .milliseconds(40)
        rig.engine.page("camera", ["on": true])
        try await rig.quiet(.milliseconds(10))
        rig.engine.page("camera", ["on": false])
        #expect(rig.host.last("cam")["on"] == false)
        try await rig.quiet(.milliseconds(80))
        #expect(!rig.media.lens.isOn && rig.host.all("cam").map { $0["on"] } == [false])
        #expect(rig.wire.all("camstate").allSatisfy { $0["on"] == false })
        // И соединение о ней не знает.
        #expect(try !rig.link.log.contains("camera"))
    }

    @Test func `запретили, пока поднималась, — не загорается`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        rig.media.lens.delay = .milliseconds(40)
        rig.engine.page("camera", ["on": true])
        try await rig.quiet(.milliseconds(10))
        rig.server("camdenied")
        #expect(rig.host.last("camallow") == ["on": false, "denied": true])
        try await rig.quiet(.milliseconds(80))
        #expect(!rig.media.lens.isOn)
    }

    @Test func `положили трубку, пока поднималась, — не загорается`() async throws {
        let rig = CallsRig()
        rig.media.lens.delay = .milliseconds(40)
        rig.engine.page("dial", ["to": "star:1", "video": true])
        try await rig.until("набор ушёл") { rig.wire.said("call") == 1 }
        rig.engine.page("hangup", [:])
        try await rig.quiet(.milliseconds(80))
        #expect(!rig.media.lens.isOn)
    }

    @Test func `прежний звонок кончился, а новому камера нужна — у него она горит`() async throws {
        let rig = CallsRig()
        rig.media.lens.delay = .milliseconds(40)
        rig.engine.page("dial", ["to": "star:1", "video": true])
        try await rig.quiet(.milliseconds(20))
        rig.engine.page("hangup", [:])
        rig.engine.page("dial", ["to": "star:1", "video": true])
        try await rig.until("камера горит") { rig.media.lens.isLive }
        try await rig.quiet(.milliseconds(80))
        #expect(rig.media.lens.isLive && rig.engine.state["cam"] == true)
    }

    @Test func `выключили — собеседнику словами, соединение остаётся`() async throws {
        let rig = CallsRig()
        try await rig.answered(video: true)
        try await rig.until("камера горит") { rig.media.lens.isLive }
        rig.wire.sent = []
        rig.engine.page("camera", ["on": false])
        #expect(rig.wire.sent == [["t": "camstate", "on": false]])
        #expect(try rig.link.log.last == "camera off")
        #expect(!rig.media.lens.isOn && rig.host.last("cam")["on"] == false)
    }

    @Test func `нельзя — спрашиваем разрешения, а не включаем`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        rig.server("camallow", ["on": false])
        rig.engine.page("camera", ["on": true])
        try await rig.quiet()
        #expect(rig.host.last("camallow") == ["on": false, "need": true] && !rig.media.lens.isOn)
    }

    @Test func `разрешение отобрали — гаснет сразу`() async throws {
        let rig = CallsRig()
        try await rig.answered(video: true)
        try await rig.until("камера горит") { rig.media.lens.isLive }
        rig.server("camallow", ["on": false])
        #expect(!rig.media.lens.isOn)
    }

    @Test func `старший включил камеру за человека`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        rig.server("camallow", ["on": true, "force": true])
        try await rig.until("камера горит") { rig.media.lens.isLive }
        #expect(rig.host.last("cam")["on"] == true)
    }

    @Test func `о своём разрешении собеседнику наша камера не гаснет`() async throws {
        let rig = CallsRig()
        try await rig.answered(video: true)
        try await rig.until("камера горит") { rig.media.lens.isLive }
        rig.server("camallow", ["on": false, "own": true, "grant": true])
        #expect(rig.media.lens.isLive)
        #expect(rig.host.last("camallow") == ["on": false, "own": true, "grant": true, "force": false])
    }

    @Test func `разрешаем собеседнику — это говорит сервер`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        rig.wire.sent = []
        rig.engine.page("allowCam", ["on": true, "force": true])
        #expect(rig.wire.sent == [["t": "camallow", "on": true, "force": true]])
    }

    @Test func `поворот`() async throws {
        let rig = CallsRig()
        try await rig.answered(video: true)
        try await rig.until("камера горит") { rig.media.lens.isLive }
        rig.engine.page("torch", ["level": 0.6])
        rig.engine.page("flip", [:])
        try await rig.until("повернулась") { rig.host.last("cam")["facing"] == "environment" }
        #expect(rig.host.last("cam")["on"] == true && rig.engine.state["torch"] == 0)
        #expect(rig.media.lens.levels == [0.6])
    }

    @Test func `выключили, пока поворачивалась, — остаётся выключенной`() async throws {
        let rig = CallsRig()
        try await rig.answered(video: true)
        try await rig.until("камера горит") { rig.media.lens.isLive }
        rig.media.lens.delay = .milliseconds(40)
        rig.engine.page("flip", [:])
        try await rig.quiet(.milliseconds(10))
        rig.engine.page("camera", ["on": false])
        try await rig.quiet(.milliseconds(80))
        #expect(!rig.media.lens.isOn && rig.host.last("cam")["on"] == false)
        #expect(rig.wire.all("camstate").last?["on"] == false)
    }

    @Test func `телефон убрали в карман и достали`() async throws {
        let rig = CallsRig()
        try await rig.answered(video: true)
        try await rig.until("камера горит") { rig.media.lens.isLive }
        rig.media.lens.disturb(false)
        #expect(rig.wire.all("camstate").last?["on"] == false && rig.host.last("cam")["on"] == false)
        rig.media.lens.disturb(true)
        #expect(rig.wire.all("camstate").last?["on"] == true && rig.host.last("cam")["on"] == true)
    }

    @Test func `ответили на видеозвонок с заблокированного экрана: снимать начнём, когда откроют`() async throws {
        let rig = CallsRig()
        rig.media.lens.isCovered = true
        try await rig.answered(video: true)
        try await rig.until("камера поднята") { rig.media.lens.isOn }
        try await rig.quiet()
        #expect(rig.wire.all("camstate").allSatisfy { $0["on"] == false })
        rig.media.lens.disturb(true)
        #expect(rig.wire.all("camstate").last?["on"] == true)
    }

    @Test func `не включилась — говорим`() async throws {
        let rig = CallsRig()
        rig.media.lens.isBroken = true
        try await rig.answered()
        rig.engine.page("camera", ["on": true])
        try await rig.until("сказали") { rig.host.all("novideo").count == 1 }
        #expect(rig.engine.state["cam"] == false)
    }

    @Test func `камера собеседника — только по его слову`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        #expect(rig.host.all("remotecam").isEmpty)
        rig.server("camstate", ["on": true])
        rig.server("micstate", ["on": false])
        #expect(rig.host.last("remotecam") == ["on": true] && rig.host.last("remotemic") == ["on": false])
        rig.server("camstate", ["on": false])
        #expect(rig.host.last("remotecam") == ["on": false])
    }
}

/// Посреди разговора: микрофон, маршрут, связь, снимок для страницы.
@MainActor struct CallsTalkTests {
    @Test func `микрофон выключили на странице — система знает, собеседник тоже, эха нет`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        rig.wire.sent = []
        rig.engine.page("mute", ["on": true])
        #expect(try !rig.link.isMicOn)
        try await rig.until("система узнала") { rig.system.log.last == "mute true" }
        try await rig.quiet()
        #expect(rig.wire.sent == [["t": "micstate", "on": false]])
        #expect(rig.host.all("muted").isEmpty && rig.system.log.filter { $0.hasPrefix("mute") }.count == 1)
    }

    @Test func `выключили на системном экране — страница знает`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        rig.wire.sent = []
        rig.system.press(.mute(true))
        try await rig.until("страница узнала") { rig.host.last("muted") == ["on": true] }
        try await rig.quiet()
        #expect(rig.wire.sent == [["t": "micstate", "on": false]] && rig.system.log.last == "mute true")
        rig.system.press(.mute(false))
        try await rig.until("включили") { rig.host.last("muted") == ["on": false] }
        #expect(try rig.link.isMicOn)
    }

    @Test func `выключили ещё до ответа — в разговоре он выключен`() async throws {
        let rig = CallsRig()
        rig.engine.page("dial", ["to": "star:1"])
        try await rig.until("набор ушёл") { rig.wire.said("call") == 1 }
        rig.server("calling", ["call": "c1", "to": "Денис"])
        rig.engine.page("mute", ["on": true])
        rig.server("accepted", ["call": "c1", "by": "Денис"])
        #expect(try !rig.link.isMicOn)
        #expect(rig.wire.all("micstate").last?["on"] == false && rig.host.last("muted") == ["on": true])
    }

    @Test func `на удержании нас не слышно, а выключенный микрофон им и остаётся`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        rig.engine.page("mute", ["on": true])
        rig.system.press(.hold(true))
        try await rig.until("отложен") { rig.voice.log.contains("hold true") }
        rig.system.press(.hold(false))
        try await rig.until("снят") { rig.voice.log.contains("hold false") }
        #expect(try !rig.link.isMicOn)
    }

    @Test func `без микрофона только слушаем`() async throws {
        let rig = CallsRig()
        rig.media.micAllowed = false
        try await rig.answered()
        #expect(try rig.link.log == ["no mic"])
    }

    @Test func `куда идёт голос`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        rig.voice.go(to: .speaker)
        #expect(rig.host.last("route")["id"] == "speaker" && rig.host.last("route")["speaker"] == true)
        #expect(rig.host.last("route")["list"].array?.count == 2)
        rig.engine.page("route", ["id": "receiver"])
        rig.engine.page("route", [:])
        #expect(rig.voice.log.suffix(2) == ["choose receiver", "choose ?"])
    }

    @Test func `связь мигнула и вернулась: гудок, слово странице, пересборки нет`() async throws {
        let rig = CallsRig { $0.iceRestart = .milliseconds(60) }
        try await rig.called()
        try await rig.connected()
        let link = try rig.link
        #expect(rig.host.last("quality") == ["quality": "good"] && rig.host.all("rejoining").isEmpty)
        link.become(.disconnected)
        #expect(rig.host.last("rejoining") == ["on": true] && rig.host.last("quality") == ["quality": "bad"])
        #expect(rig.sounds.log.last == "loop rejoin")
        link.become(.connected)
        #expect(rig.host.last("rejoining") == ["on": false] && rig.sounds.log.last == "once back")
        try await rig.quiet(.milliseconds(120))
        #expect(rig.wire.said("sdp") == 1)
    }

    @Test(arguments: [true, false]) func `не вернулась — пересобирает только звонивший`(isCaller: Bool) async throws {
        let rig = CallsRig { $0.iceRestart = .milliseconds(30) }
        try await isCaller ? rig.called() : rig.answered()
        try await rig.connected()
        rig.wire.sent = []
        try rig.link.become(.disconnected)
        try await rig.quiet(.milliseconds(90))
        #expect(rig.wire.said("sdp") == (isCaller ? 1 : 0))
        if isCaller { #expect(rig.wire.first("sdp")["data"]["sdp"].string?.hasSuffix("заново") == true) }
    }

    @Test func `смайлы сверки — когда соединились, и один раз`() async throws {
        let rig = CallsRig()
        try await rig.called()
        #expect(rig.host.all("safety").isEmpty)
        try await rig.connected()
        #expect(rig.host.all("safety").map { $0["emoji"].array?.count } == [4])
        try rig.link.become(.disconnected)
        try rig.link.become(.connected)
        #expect(rig.host.all("safety").count == 1)
    }

    @Test(arguments: [(0.0, 0.01, "good"), (4, 0.01, "weak"), (20, 0.01, "bad"), (0, 0.06, "weak"), (0, 0.2, "bad")])
    func `качество — по потерям и дрожанию`(lost: Double, jitter: Double, quality: String) async throws {
        let rig = CallsRig { $0.stats = .milliseconds(10) }
        try await rig.called()
        try rig.link.numbers.jitter = jitter
        try rig.link.flow = (came: 100, lost: lost)
        try await rig.quiet(.milliseconds(100))
        #expect(rig.host.all("quality").map { $0["quality"].string } == [quality])
    }

    @Test func `тишина в трубке — плохо`() async throws {
        let rig = CallsRig { $0.stats = .milliseconds(15) }
        try await rig.called()
        try rig.link.numbers = LinkStats(received: 100, lost: 0, jitter: 0)
        try await rig.until("плохо") { rig.engine.state["quality"] == "bad" }
    }

    @Test func `пропуск стареет — берём новый и отдаём живому соединению`() async throws {
        let rig = CallsRig { ($0.stats, $0.iceStale) = (.milliseconds(15), .milliseconds(40)) }
        rig.ready(["ice": [["urls": "turn:первый"]]])
        try await rig.called()
        #expect(rig.media.given == [[["urls": "turn:первый"]]])
        try await rig.until("свежий пропуск") { try rig.link.passes.last == [["urls": "turn:свежий"]] }
        #expect(rig.phase == "talking")
    }

    @Test func `пропуск не дали — просим не чаще, чем раз в срок`() async throws {
        let rig = CallsRig { ($0.stats, $0.iceStale, $0.iceRetry) = (.milliseconds(10), .milliseconds(10), .milliseconds(200)) }
        rig.wire.pass = nil
        try await rig.called()
        try await rig.quiet(.milliseconds(120))
        #expect(rig.wire.asked == ["/api/call/ice"])
        #expect(try rig.link.passes.isEmpty)
    }

    @Test func `громкость — восемь раз в секунду и только на экране`() async throws {
        let rig = CallsRig { $0.levels = .milliseconds(10) }
        try await rig.answered()
        try rig.link.numbers = LinkStats(received: 1, mine: 0.25, theirs: 0.5)
        try await rig.until("громкость пошла") { rig.host.levels.last == ["me": 0.25, "peer": 0.5] }
        rig.host.isOnScreen = false
        try await rig.quiet()
        let count = rig.host.levels.count
        try await rig.quiet(.milliseconds(60))
        #expect(rig.host.levels.count == count)
        #expect(CallPace().levels == .milliseconds(125))
    }

    @Test func `кандидаты, обогнавшие описание, ждут его`() async throws {
        let rig = CallsRig()
        try await rig.answered()
        rig.server("ice", ["call": "c1", "data": ["candidate": "ранний"]])
        try await rig.quiet()
        #expect(try rig.link.log == ["mic"])
        rig.server("sdp", ["call": "c1", "data": CallsRig.sdp("offer", "предложение")])
        rig.server("ice", ["call": "c1", "data": ["candidate": "поздний"]])
        try await rig.until("все приняты") { try rig.link.log.count == 4 }
        #expect(try rig.link.log == ["mic", "remote предложение", "candidate ранний", "candidate поздний"])
        #expect(rig.wire.first("sdp")["data"] == CallsRig.sdp("answer", "ответ 1"))
    }

    @Test func `предложили разом: звонивший стоит на своём, ответивший уступает и предлагает снова`() async throws {
        let caller = CallsRig()
        try await caller.called()
        caller.server("sdp", ["call": "c1", "data": CallsRig.sdp("offer", "встречное")])
        try await caller.quiet()
        #expect(try !caller.link.isStable && caller.link.theirs == nil)

        let callee = CallsRig()
        try await callee.answered()
        try await callee.connected()
        let link = try callee.link
        link.hasUnsettledCamera = true
        callee.engine.page("camera", ["on": true])
        try await callee.until("своё предложение") { !link.isStable }
        callee.server("sdp", ["call": "c1", "data": CallsRig.sdp("offer", "встречное")])
        try await callee.until("уступил, ответил и предложил снова") { !link.isStable && link.theirs?.text == "встречное" }
        #expect(link.log.contains("rollback"))
        #expect(callee.wire.all("sdp").suffix(2).map { $0["data"]["type"] } == ["answer", "offer"])
    }

    @Test func `снимок для страницы: она спала и просыпается посреди разговора`() async throws {
        let rig = CallsRig()
        rig.ready(["peer": "star:1", "recent": [["who": "Олеся"]]])
        rig.engine.sync()
        var shot = rig.host.last("sync")
        #expect(shot["call"].isNull && shot["me"] == "Максим" && shot["peer"] == "star:1" && shot["ready"] == true)
        try await rig.ring()
        rig.engine.sync()
        #expect(rig.host.last("sync")["call"]["state"] == "ring")
        rig.system.press(.answer)
        try await rig.until("ответ ушёл") { rig.wire.said("accept") == 1 }
        rig.server("joined", ["call": "c1", "peer": "Денис"])
        rig.server("camallow", ["on": true, "grant": true])
        rig.server("camstate", ["on": true])
        rig.server("micstate", ["on": false])
        rig.engine.page("mute", ["on": true])
        rig.voice.go(to: .speaker)
        rig.engine.page("sync", [:])
        shot = rig.host.last("sync")
        #expect(shot["call"]["state"] == "talking" && shot["call"]["id"] == "c1" && shot["call"]["dir"] == "in")
        #expect((shot["call"]["since"].double ?? 0) > 1_700_000_000_000)
        #expect(shot["muted"] == true && shot["remoteCam"] == true && shot["remoteMic"] == false)
        #expect(shot["camOk"] == true && shot["camGrant"] == true && shot["route"]["id"] == "speaker")
        #expect(shot["roster"].array?.count == 1 && shot["recent"].array?.count == 1)
    }

    @Test func `пока сервер на набор не ответил, странице показывать нечего`() async throws {
        let rig = CallsRig()
        rig.engine.page("dial", ["to": "star:1"])
        try await rig.until("набор ушёл") { rig.wire.said("call") == 1 }
        rig.engine.sync()
        #expect(rig.host.last("sync")["call"].isNull)
    }

    @Test func `следующий звонок начинается с чистого листа`() async throws {
        let rig = CallsRig()
        try await rig.answered(video: true)
        rig.engine.page("mute", ["on": true])
        rig.server("camstate", ["on": true])
        rig.server("end", ["call": "c1", "why": "hangup", "say": ""])
        rig.engine.sync()
        let shot = rig.host.last("sync")
        for key in ["muted", "remoteCam", "camOk", "camGrant", "rejoin", "cam"] { #expect(shot[key] == false, "\(key)") }
        #expect(shot["remoteMic"] == true && shot["safety"].isNull && shot["quality"] == "")
    }

    @Test(arguments: [(true, "mic"), (false, "nomic")]) func `микрофон спрашиваем заранее`(says: Bool, event: String) async throws {
        let rig = CallsRig()
        (rig.media.micAllowed, rig.media.camAllowed, rig.media.says) = (nil, nil, says)
        rig.engine.page("warm", [:])
        try await rig.until("спросили") { rig.host.all(event).count == 1 }
        #expect(rig.media.asked == ["mic", "cam"])
    }

    @Test func `прежний звонок система ещё закрывает — набираем со второго раза`() async throws {
        let rig = CallsRig()
        rig.system.crowded = 1
        rig.engine.page("dial", ["to": "star:1"])
        try await rig.until("набор ушёл, звук включён") { rig.wire.said("call") == 1 && rig.voice.isOn }
        #expect(rig.engine.state["bySystem"] == true && rig.system.log == ["start"])
        #expect(rig.voice.log == ["begin", "system on"])
    }
}
