#if STAND
import Testing
@testable import STAR

/// Дорожка, на которой приложение живёт в кармане: умолкнет — и ни звонка, ни сообщения.
struct SilenceTests {
    private final class TestHorn: Horn {
        var isPlaying = false, isFine = true, count = 0, renewed = 0
        func play() -> Bool {
            count += 1
            isPlaying = isFine
            return isFine
        }
        func stop() { isPlaying = false }
        func renew() { renewed += 1 }
    }
    private let clock = HandClock(), horn = TestHorn(), track: SilentTrack

    init() { track = SilentTrack(later: clock, horn: horn) }

    @Test func `убрали телефон — играет; через две секунды завели ещё раз, что бы она о себе ни думала`() async {
        track.keep()
        #expect(horn.count == 1 && track.isPlaying)
        await clock.pass(1.9)
        #expect(horn.count == 1)
        await clock.pass(0.2)
        #expect(horn.count == 2)
        await clock.pass(60)
        #expect(horn.count == 2)                                              // дальше верим ей: играет — не трогаем
    }

    @Test func `замолчала сама — раз в пятнадцать секунд это видно`() async {
        track.keep()
        await clock.pass(3)
        horn.isPlaying = false
        await clock.pass(15)
        #expect(horn.count == 3 && track.isPlaying)
    }

    @Test func `не заиграла — пробуем каждые две секунды`() async {
        horn.isFine = false
        track.keep()
        await clock.pass(6.1)
        #expect(horn.count == 4 && !track.isPlaying)
        horn.isFine = true
        await clock.pass(2)
        #expect(track.isPlaying)
    }

    @Test func `звук у звонка — молчит; договорили — играет снова; вернулись — не нужна`() async {
        track.keep()
        track.yield()
        await clock.pass(30)
        #expect(horn.count == 1 && !track.isPlaying)
        track.keep()
        #expect(!track.isPlaying)
        track.resume()
        #expect(horn.count == 2 && track.isPlaying)
        track.rest()
        await clock.pass(30)
        #expect(horn.count == 2 && !track.isPlaying)
    }
}
#endif
