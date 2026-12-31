import Testing
@testable import STAR

/// Звук телефона включают система, мы и сам WebRTC, а счёт у них общий. Как бы ни сложилось, в разговоре звук идёт, а
/// после — выключен и счёт сошёлся.
@MainActor struct CallsPowerTests {
    /// Когда WebRTC узнаёт, что можно играть: сразу, погодя — он живёт в своём потоке — или соединения ещё нет.
    enum Library: CaseIterable { case prompt, late, absent }

    private func check(_ library: Library, _ story: (Power, Session) -> Void) {
        let session = Session(library), power = Power(session)
        story(power, session)
        session.settle()
        #expect(session.isOn && session.isActive && session.isAudioEnabled)
        #expect(session.isPlaying == (library != .absent))
        power.off()
        session.settle()
        #expect(!session.isOn && !session.isActive && !session.isAudioEnabled && !session.isPlaying)
        #expect(session.count == 0)
        // Второй раз выключать нечего.
        power.off()
        session.settle()
        #expect(session.count == 0)
    }

    @Test(arguments: Library.allCases) func `включила система`(library: Library) {
        check(library) { power, session in
            session.isOn = true
            #expect(power.activated() == nil)
        }
    }

    @Test(arguments: Library.allCases) func `система сказала дважды`(library: Library) {
        check(library) { power, session in
            session.isOn = true
            _ = power.activated()
            session.settle()
            _ = power.activated()
        }
    }

    @Test(arguments: Library.allCases) func `система промолчала — включили сами`(library: Library) {
        check(library) { power, _ in #expect(power.activate() == nil) }
    }

    @Test(arguments: Library.allCases) func `система опоздала`(library: Library) {
        check(library) { power, session in
            _ = power.activate()
            session.settle()
            _ = power.activated()
        }
    }

    @Test(arguments: Library.allCases) func `система опередила`(library: Library) {
        check(library) { power, session in
            session.isOn = true
            _ = power.activated()
            session.settle()
            let count = session.count
            #expect(power.activate() == nil)
            session.settle()
            // Звук уже идёт: ещё одно включение — щелчок посреди разговора.
            #expect(session.count == count)
        }
    }

    @Test(arguments: Library.allCases) func `не дали, а со второго раза дали`(library: Library) {
        check(library) { power, session in
            session.refuses = true
            #expect(power.activate() != nil)
            session.settle()
            #expect(!session.isPlaying && !session.isOn)
            session.refuses = false
            #expect(power.resume() == nil)
        }
    }

    @Test(arguments: Library.allCases) func `не дали, но включила система`(library: Library) {
        check(library) { power, session in
            session.refuses = true
            _ = power.activate()
            session.settle()
            session.refuses = false
            session.isOn = true
            _ = power.activated()
        }
    }

    /// Сотовый звонок или Siri посреди разговора. Вернуть звук библиотеке удаётся не всегда.
    @Test(arguments: Library.allCases, [(true, true), (true, false), (false, true), (false, false)])
    func `звук забрали и вернули`(library: Library, how: (isBySystem: Bool, isRestored: Bool)) {
        check(library) { power, session in
            if how.isBySystem { session.isOn = true }
            _ = how.isBySystem ? power.activated() : power.activate()
            session.settle()
            session.interrupt()
            if how.isRestored { session.restore() }
            #expect(power.resume() == nil)
        }
    }

    /// Сотовый звонок взяли, а наш отложили. Звук при этом могли и не забирать.
    @Test(arguments: Library.allCases, [true, false]) func `отложили и вернулись`(library: Library, isTaken: Bool) {
        check(library) { power, session in
            session.isOn = true
            _ = power.activated()
            session.settle()
            power.hush()
            session.settle()
            #expect(!session.isPlaying)
            if isTaken { session.interrupt() }
            #expect(power.resume() == nil)
        }
    }

    @Test func `перед звонком звук свободен, а начатый звонок не трогаем`() {
        let session = Session(.prompt), power = Power(session)
        session.isOn = true                                 // тишина в кармане
        power.clear()
        #expect(!session.isOn && session.count == 0)
        _ = power.activate()
        power.clear()
        #expect(session.isOn)
    }
}

/// Звуковая сессия так, как её ведёт RTCAudioSession: включает настоящий звук первым включением, выключает последним.
private final class Session: PhoneSound {
    /// Включён ли звук телефона на деле.
    var isOn = false
    var refuses = false
    private(set) var isActive = false, isPlaying = false
    /// Лишний возврат уводит счёт ниже нуля.
    private(set) var count = 0
    private let library: CallsPowerTests.Library
    private var isCounted = false
    private var news: [Bool] = []

    enum Refusal: Error { case no }

    init(_ library: CallsPowerTests.Library) { self.library = library }

    var isAudioEnabled = false {
        didSet {
            guard isAudioEnabled != oldValue else { return }
            news.append(isAudioEnabled)
            if library == .prompt { settle() }
        }
    }

    func turn(_ on: Bool) throws {
        if on {
            if !isActive {
                if refuses { throw Refusal.no }
                (isActive, isOn) = (true, true)
            }
            count += 1
        } else {
            if isActive, count == 1 { (isActive, isOn) = (false, false) }
            count -= 1
        }
    }

    func turned(_ on: Bool) {
        isActive = on
        count += on ? 1 : -1
    }

    func shut(telling others: Bool) throws { isOn = false }

    /// WebRTC услышал, что играть можно или нельзя: сам включает звук и сам возвращает включение.
    func settle() {
        defer { news = [] }
        guard library != .absent else { return }
        for canPlay in news {
            if canPlay {
                isCounted = (try? turn(true)) != nil
            } else if isCounted {
                try? turn(false)
                isCounted = false
            }
            isPlaying = isCounted
        }
    }

    func interrupt() { (isActive, isOn) = (false, false) }
    func restore() { if count > 0 { (isActive, isOn) = (true, true) } }
}
