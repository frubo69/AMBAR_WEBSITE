import AVFoundation
import UIKit
import WebKit

/// Телефон глазами приложения. Стенд и тесты подставляют своё: мак не должен ни о чём спрашивать.
struct Phone {
    var vault: any Vault
    var carry: Server.Carrier
    var line: (URL) -> any Line
    var reach: any Reach
    var later: any Later
    var haptics: any Haptics
    var centre: any NoticeCentre
    var silence: any Silence
    var refresh: any Refresh
    /// Спросить разом всё, без чего не позвонить: на заблокированном экране телефон уже не спросит.
    var ask: () async -> Void
    var memory: UserDefaults
    var store: () -> WKWebsiteDataStore
    var outside: (URL) -> Void
    var paste: () -> String?
    var offer: Documents.Offer
    /// До iOS 18.4 выбор файлов приложению не отдают: там он системный, с меню.
    var gallery: (any Gallery)?
    /// Чем записывать голосовые и кружки. Файл страница забирает той же дорогой, что и фото, — тоже с iOS 18.4.
    var studio: Studio?
    var calls: (any Wire, any CallHost) -> any Calls

    static func real() -> Phone {
        let later = MainLater(), centre = SystemCentre()
        var gallery: (any Gallery)?, studio: Studio?
        if #available(iOS 18.4, *) { (gallery, studio) = (PhoneGallery(), .phone) }
        return Phone(vault: Keychain(), carry: Server.network, line: WebLine.init, reach: PathReach(), later: later,
                     haptics: TapticEngine(), centre: centre, silence: SilentTrack(later: later), refresh: SystemRefresh(),
                     ask: {
                         await centre.ask()
                         _ = await AVCaptureDevice.requestAccess(for: .audio)
                         _ = await AVCaptureDevice.requestAccess(for: .video)
                     },
                     memory: .standard, store: { .default() }, outside: Outside.open,
                     paste: { UIPasteboard.general.string }, offer: Documents.sheet, gallery: gallery, studio: studio, calls: Assembly.calls)
    }
}

/// Всё, что открывается не в приложении.
enum Outside {
    private static let schemes: Set = ["http", "https", "tg", "tel", "mailto", "sms", "maps", "facetime"]

    static func open(_ url: URL) {
        guard schemes.contains(url.scheme?.lowercased() ?? "") else { return }
        UIApplication.shared.open(url)
    }
}
