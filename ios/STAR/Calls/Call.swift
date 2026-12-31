import Foundation

/// Звонок от первого гудка до отбоя. В приложении он всегда один.
struct Call {
    enum Direction: String { case incoming = "in", outgoing = "out" }

    enum Phase: String {
        case dialing      // набрали, сервер ещё не ответил
        case calling      // у собеседника звонит
        case ringing      // звонят нам
        case answering    // трубку сняли, сервер ещё не соединил
        case talking
    }

    /// Имя звонка для системы: ей нужен UUID, а серверный номер появляется позже.
    let uuid = UUID()
    let direction: Direction
    var phase: Phase
    var id = ""
    /// Как подписан собеседник. Ключа, в котором бывает номер телеграма, здесь нет.
    var peer: String
    var order = ""
    var kind = ""
    var note = ""
    var video = false
    var since: Date?
    /// Звонком ведает система (CallKit): она включает и выключает звук.
    var bySystem = false

    /// То, что знает о звонке страница.
    var fields: Fields {
        ["id": .string(id), "peer": .string(peer), "dir": .string(direction.rawValue), "order": .string(order),
         "kind": .string(kind), "note": .string(note), "video": .bool(video),
         "since": .number(since.map { ($0.timeIntervalSince1970 * 1000).rounded() } ?? 0)]
    }

    /// Как звонок называется в снимке для страницы. Пока сервер не ответил, показывать ей нечего.
    var stateForPage: String? {
        switch phase {
        case .dialing: nil
        case .calling: "calling"
        case .ringing, .answering: "ring"
        case .talking: "talking"
        }
    }
}

/// Сроки. Отдельно — чтобы тесты и стенд не ждали минутами.
struct CallPace {
    var stats = Duration.seconds(3)
    var levels = Duration.milliseconds(125)
    /// Связь мигнула: столько ждём, прежде чем собирать её заново.
    var iceRestart = Duration.seconds(4)
    /// Пропуск к ретранслятору живёт десять минут: на девятой берём новый.
    var iceStale = Duration.seconds(480)
    var iceRetry = Duration.seconds(20)
    /// Набрали без связи с сервером: столько ждём её.
    var wireWait = Duration.seconds(8)
    /// Сервер молчит в ответ на набор или на снятую трубку.
    var replyWait = Duration.seconds(20)
    /// Нам звонили, и связь с сервером пропала: звонок на нём ещё идёт.
    var ringWithoutWire = Duration.seconds(25)
    /// Она пропала посреди разговора: голос идёт мимо сервера, трубку не кладём. Сервер ждёт нас столько же.
    var talkWithoutWire = Duration.seconds(20)
    /// Звук звонка включает и выключает система. Молчит дольше — делаем это сами.
    var soundBySystem = Duration.milliseconds(1500)
    /// Сервер звонит полторы минуты.
    var ringLife = Duration.seconds(95)
    /// Звонок сняли: сервер следом присылает «недавние», из них видно, пропущенный ли он.
    var missedNews = Duration.seconds(4)
}
