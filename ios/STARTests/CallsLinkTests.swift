#if STAND
import Foundation
import LiveKitWebRTC
import Testing
@testable import STAR

/// Договорённости настоящей WebRTC — без сети: описания переходят из рук в руки, кандидаты никуда не идут.
@MainActor struct CallsLinkTests {
    private let mine: any Link, theirs: any Link
    private let myCamera: any Camera, theirCamera: any Camera
    private let media = (StandMedia(), StandMedia())

    init() throws {
        mine = try #require(media.0.link(ice: []))
        theirs = try #require(media.1.link(ice: []))
        (myCamera, theirCamera) = (media.0.camera, media.1.camera)
        mine.open(mic: true)
        theirs.open(mic: true)
    }

    /// Один обмен: предложение и ответ.
    private func settle(from a: any Link, to b: any Link) async throws {
        let offer = try await a.offer(restart: false)
        try await a.setLocal(offer)
        try await b.setRemote(offer)
        let answer = try await b.answer()
        try await b.setLocal(answer)
        try await a.setRemote(answer)
        #expect(a.isStable && b.isStable)
    }

    /// Отправляет ли сторона картинку: так написано в её последнем слове о видео.
    private func shows(_ link: any Link) async throws -> Bool {
        let text = try await link.offer(restart: false).text
        guard let video = text.range(of: "m=video") else { return false }
        return text[video.lowerBound...].contains("a=sendrecv") || text[video.lowerBound...].contains("a=sendonly")
    }

    @Test func `голосовой: мест для картинки нет, включили — надо договориться`() async throws {
        try await settle(from: mine, to: theirs)
        #expect(!mine.hasUnsettledCamera)
        #expect(mine.send(myCamera))
        #expect(mine.hasUnsettledCamera)
        try await settle(from: mine, to: theirs)
        #expect(!mine.hasUnsettledCamera)
    }

    @Test func `собеседник включил камеру раньше — о своей договариваемся тоже`() async throws {
        try await settle(from: mine, to: theirs)
        #expect(theirs.send(theirCamera))
        try await settle(from: theirs, to: mine)
        #expect(!theirs.hasUnsettledCamera)
        #expect(mine.send(myCamera))
        #expect(mine.hasUnsettledCamera)
        try await settle(from: mine, to: theirs)
        #expect(!mine.hasUnsettledCamera && !theirs.hasUnsettledCamera)
        #expect(try await shows(mine))
        #expect(try await shows(theirs))
    }

    @Test func `видеозвонок, ответили без камеры, включили позже`() async throws {
        #expect(mine.send(myCamera))
        try await settle(from: mine, to: theirs)
        #expect(!mine.hasUnsettledCamera && !theirs.hasUnsettledCamera)
        #expect(theirs.send(theirCamera))
        #expect(theirs.hasUnsettledCamera)
        try await settle(from: theirs, to: mine)
        #expect(!theirs.hasUnsettledCamera)
        #expect(try await shows(theirs))
    }

    @Test func `оба выключили и включили снова — договариваться не о чем`() async throws {
        #expect(mine.send(myCamera))
        #expect(theirs.send(theirCamera))
        try await settle(from: mine, to: theirs)
        #expect(!mine.hasUnsettledCamera && !theirs.hasUnsettledCamera)
        for (link, camera) in [(mine, myCamera), (theirs, theirCamera)] {
            _ = link.send(nil)
            #expect(!link.hasUnsettledCamera)
            #expect(!link.send(camera))
            #expect(!link.hasUnsettledCamera)
        }
    }

    @Test func `пока нас не было, договаривались о другом: место на приём, выключали и включали`() async throws {
        #expect(theirs.send(theirCamera))
        try await settle(from: mine, to: theirs)
        try await settle(from: theirs, to: mine)
        #expect(mine.send(myCamera))
        _ = mine.send(nil)
        #expect(!mine.hasUnsettledCamera)
        #expect(mine.send(myCamera))
        try await settle(from: mine, to: theirs)
        #expect(!mine.hasUnsettledCamera)
    }

    @Test func `откат своего предложения: камера остаётся неоговорённой`() async throws {
        try await settle(from: mine, to: theirs)
        #expect(theirs.send(theirCamera))
        let offer = try await theirs.offer(restart: false)
        try await theirs.setLocal(offer)
        #expect(!theirs.isStable)
        try await theirs.rollback()
        #expect(theirs.isStable && theirs.hasUnsettledCamera)
        try await settle(from: mine, to: theirs)
        #expect(theirs.hasUnsettledCamera)
        try await settle(from: theirs, to: mine)
        #expect(!theirs.hasUnsettledCamera)
    }

    @Test func `картинка — не больше шестисот килобит и двадцати четырёх кадров, как бы ни договаривались`() async throws {
        func limit(_ link: any Link) -> [Int]? { (link as? RTCLink)?.videoLimit }
        let whole = [600_000, 24]
        try await settle(from: mine, to: theirs)
        #expect(limit(mine) == nil)
        _ = mine.send(myCamera)                             // включили посреди разговора
        try await settle(from: mine, to: theirs)
        #expect(limit(mine) == whole)
        _ = mine.send(nil)
        _ = mine.send(myCamera)                             // выключили и включили
        #expect(limit(mine) == whole)

        _ = theirs.send(theirCamera)                        // место завёл собеседник, а своё предложение откатили
        try await theirs.setLocal(theirs.offer(restart: false))
        try await theirs.rollback()
        try await settle(from: mine, to: theirs)
        try await settle(from: theirs, to: mine)
        #expect(limit(theirs) == whole)
        try await settle(from: mine, to: theirs)
        #expect(limit(mine) == whole && limit(theirs) == whole)
    }

    @Test func `видео в договорённости есть только у включившего`() async throws {
        #expect(mine.send(myCamera))
        try await settle(from: mine, to: theirs)
        #expect(try await shows(mine))
        #expect(try await !shows(theirs))
    }
}
#endif
