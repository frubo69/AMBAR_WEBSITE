import Foundation
import Testing
import UIKit
import UniformTypeIdentifiers
import WebKit
@testable import STAR

struct BacklogTests {
    @Test func `порядок цел, снимок заменяет прежние события`() {
        var backlog = Backlog()
        backlog.add("call", ["t": "ring", "d": 1])
        backlog.add("open", ["room": "а"])
        backlog.add("call", ["t": "sync", "d": 2])
        backlog.add("call", ["t": "roster", "d": 3])
        backlog.add("call", ["t": "calling", "d": 4])
        backlog.add("call", ["t": "roster", "d": 5])
        backlog.add("open", ["room": "б"])
        let items = backlog.drain()
        #expect(items.map { $0.type } == ["call", "call", "call", "open"])
        #expect(items.map { $0.data["d"] } == [2, 4, 5, nil] && items[3].data["room"] == "б")
        #expect(backlog.items.isEmpty)
    }

    @Test func `не растёт без конца`() {
        var backlog = Backlog()
        for n in 0..<1000 { backlog.add("call", ["t": "ended", "d": .number(Double(n))]) }
        #expect(backlog.items.count == 300 && backlog.items.last?.data["d"] == 999)
    }
}

struct BridgeTests {
    let bridge = Bridge(origin: URL(string: "http://127.0.0.1:8903/owner/")!)

    @Test func `до «готово» копит, страница началась заново — копит снова`() {
        var heard: [String] = []
        bridge.onSend = { type, _ in heard.append(type) }
        bridge.push("open", ["room": "а"])
        #expect(!bridge.isReady && bridge.backlog.items.count == 1)
        bridge.receive(from: "page", "ready", [:])
        #expect(bridge.isReady && bridge.backlog.items.isEmpty)
        bridge.push("here", ["on": true])
        #expect(bridge.backlog.items.isEmpty)
        bridge.receive(from: "page", "boot", [:])
        bridge.push("here", ["on": true])
        #expect(!bridge.isReady && bridge.backlog.items.count == 1)
        #expect(heard == ["ready", "boot"])
    }

    @Test func `слова телеграму — отдельно от слов приложению`() {
        var page: [String] = [], telegram: [String] = []
        bridge.onSend = { type, _ in page.append(type) }
        bridge.onTelegram = { type, _ in telegram.append(type) }
        bridge.receive(from: "tg", "web_app_ready", .null)
        bridge.receive(from: "page", "haptic", ["k": "light"])
        #expect(page == ["haptic"] && telegram == ["web_app_ready"])
    }

    @Test func `телеграмом прикидываемся только на странице STAR`() {
        #expect(Bridge.script(telegram: true).contains("TelegramWebviewProxy"))
        #expect(!Bridge.script(telegram: false).contains("TelegramWebviewProxy"))
        #expect(bridge.ownOrigin.absoluteString == "http://127.0.0.1:8903")
    }
}

final class FakeHands: TelegramRole.Hands {
    var replies: [(type: String, data: JSON)] = [], felt: [Feel] = [], opened: [URL] = [], saved: [String] = []
    var popups: [TelegramRole.Popup] = [], button: String? = ""
    var scanning: ((String?) -> Void)?
    var clipboard: String? = "из буфера"
    var place = TelegramRole.Measure(width: 440, height: 956, top: 62, bottom: 34)
    var hasHidden = false

    func reply(_ type: String, _ data: JSON) { replies.append((type, data)) }
    func measure() -> TelegramRole.Measure { place }
    func feel(_ feel: Feel, _ strength: Double) { felt.append(feel) }
    func ask(_ popup: TelegramRole.Popup, _ answer: @escaping (String?) -> Void) { popups.append(popup); answer(button) }
    func open(_ url: URL) { opened.append(url) }
    func scan(_ title: String, _ found: @escaping (String?) -> Void) { scanning = found }
    func stopScan() { scanning?(nil) }
    func hideKeyboard() { hasHidden = true }
    func save(_ url: URL, name: String) { saved.append(name) }
}

struct TelegramRoleTests {
    let hands = FakeHands(), role: TelegramRole, memory = freshMemory()

    init() {
        role = TelegramRole(cloud: memory)
        role.hands = hands
    }

    private func said(_ type: String, _ data: JSON = [:]) -> (type: String, data: JSON)? {
        hands.replies = []
        role.received(type, data)
        return hands.replies.last
    }

    @Test func `размеры и вырезы`() {
        #expect(said("web_app_request_viewport")?.data == ["width": 440, "height": 956, "is_state_stable": true, "is_expanded": true])
        #expect(said("web_app_request_safe_area")?.data == ["top": 62, "bottom": 34, "left": 0, "right": 0])
        #expect(said("web_app_request_content_safe_area")?.data == ["top": 0, "bottom": 0, "left": 0, "right": 0])
        #expect(said("web_app_expand")?.type == "viewport_changed")
        #expect(said("web_app_request_theme")?.data == ["theme_params": TelegramRole.theme])
    }

    @Test func `на полный экран — «не умею»`() {
        let answer = said("web_app_request_fullscreen")
        #expect(answer?.type == "fullscreen_failed" && answer?.data == ["error": "UNSUPPORTED"])
    }

    @Test func `отклик`() {
        role.received("web_app_trigger_haptic_feedback", ["type": "impact", "impact_style": "rigid"])
        role.received("web_app_trigger_haptic_feedback", ["type": "notification", "notification_type": "warning"])
        role.received("web_app_trigger_haptic_feedback", ["type": "selection_change"])
        role.received("web_app_trigger_haptic_feedback", ["type": "impact", "impact_style": "чужой"])
        role.received("web_app_trigger_haptic_feedback", .null)
        #expect(hands.felt == [.rigid, .warning, .selection])
    }

    @Test func `окно с вопросом`() {
        hands.button = "ok"
        let answer = said("web_app_open_popup", ["title": "Т", "message": "М", "buttons": [
            ["type": "ok", "id": "ok"], ["type": "cancel", "id": ""], ["type": "destructive", "id": "x", "text": "Удалить"], ["type": "default", "id": "d", "text": "Ещё"], ["type": "close"],
        ]])
        #expect(answer?.type == "popup_closed" && answer?.data == ["button_id": "ok"])
        #expect(hands.popups[0].buttons.map(\.text) == ["ОК", "Отмена", "Удалить", "Ещё", "Закрыть"])
        #expect(hands.popups[0].buttons.map(\.style) == [.plain, .cancel, .destructive, .plain, .plain])
        #expect(TelegramRole.Popup(["message": "М"]).buttons.count == 1)     // без кнопок окно было бы не закрыть
        hands.button = nil
        #expect(said("web_app_open_popup", ["message": "М"])?.data == [:])
    }

    @Test func `хранилище: записал, прочитал, стёр, забыл всё`() {
        func call(_ method: String, _ params: JSON) -> JSON? { said("web_app_invoke_custom_method", ["req_id": "7", "method": .string(method), "params": params])?.data }
        #expect(call("saveStorageValue", ["key": "а", "value": "1"]) == ["req_id": "7", "result": true])
        #expect(call("getStorageValues", ["keys": ["а", "б"]]) == ["req_id": "7", "result": ["а": "1", "б": ""]])
        #expect(call("getStorageKeys", [:]) == ["req_id": "7", "result": ["а"]])
        #expect(call("deleteStorageValues", ["keys": ["а"]]) == ["req_id": "7", "result": true])
        #expect(call("getStorageValues", ["keys": ["а"]]) == ["req_id": "7", "result": ["а": ""]])
        #expect(call("чужое", [:]) == ["req_id": "7", "result": nil])
        _ = call("saveStorageValue", ["key": "в", "value": "2"])
        #expect(said("web_app_device_storage_save_key", ["req_id": "8", "key": "г", "value": "3"])?.type == "device_storage_key_saved")
        #expect(said("web_app_device_storage_get_key", ["req_id": "9", "key": "г"])?.data == ["req_id": "9", "value": "3"])
        memory.set(5, forKey: "лента")
        role.forgetAll()
        #expect(call("getStorageKeys", [:])?["result"] == [])
        #expect(said("web_app_device_storage_get_key", ["req_id": "9", "key": "г"])?.data == ["req_id": "9", "value": nil])
        #expect(memory.integer(forKey: "лента") == 5)
    }

    @Test func `ссылки, буфер, клавиатура, скачать`() {
        role.received("web_app_open_link", ["url": "https://example.com/a?b=1"])
        role.received("web_app_open_tg_link", ["path_full": "/bot?start=1"])
        #expect(hands.opened.map(\.absoluteString) == ["https://example.com/a?b=1", "https://t.me/bot?start=1"])
        #expect(said("web_app_read_text_from_clipboard", ["req_id": "1"])?.data == ["req_id": "1", "data": "из буфера"])
        hands.clipboard = nil
        #expect(said("web_app_read_text_from_clipboard", ["req_id": "1"])?.data == ["req_id": "1", "data": nil])
        role.received("web_app_hide_keyboard", [:])
        #expect(hands.hasHidden)
        #expect(said("web_app_request_file_download", ["url": "https://example.com/x.pdf", "file_name": "Счёт.pdf"])?.data == ["status": "downloading"])
        #expect(hands.saved == ["Счёт.pdf"])
        #expect(said("web_app_request_file_download", ["url": "file:///etc/passwd", "file_name": "x"])?.data == ["status": "cancelled"])
        #expect(hands.saved.count == 1)
    }

    @Test func `сканер`() {
        role.received("web_app_open_scan_qr_popup", ["text": "Штрихкод"])
        hands.replies = []
        hands.scanning?("4600000000000")
        #expect(hands.replies.last?.type == "qr_text_received" && hands.replies.last?.data == ["data": "4600000000000"])
        role.received("web_app_close_scan_qr_popup", [:])
        #expect(hands.replies.last?.type == "scan_qr_popup_closed")
    }

    @Test(arguments: ["web_app_check_location", "web_app_request_location", "web_app_biometry_get_info", "web_app_start_accelerometer", "web_app_start_gyroscope",
                      "web_app_start_device_orientation", "web_app_check_home_screen", "web_app_request_write_access", "web_app_request_phone", "web_app_open_invoice",
                      "web_app_send_prepared_message", "web_app_set_emoji_status", "web_app_request_emoji_status_access", "web_app_secure_storage_get_key"])
    func `чего нет — говорим сразу`(type: String) { #expect(said(type)?.type.isEmpty == false) }

    @Test(arguments: ["web_app_ready", "web_app_close", "web_app_exit_fullscreen", "web_app_setup_back_button", "web_app_setup_main_button", "web_app_set_header_color",
                      "web_app_setup_closing_behavior", "web_app_setup_swipe_behavior", "web_app_toggle_orientation_lock", "совсем чужое"])
    func `остальное молча`(type: String) { #expect(said(type) == nil) }
}

/// «Фото и видео» в чате: медиатеку показываем сами, всё остальное выбирает система.
struct PickTests {
    private let screen: PageScreen, gallery = FakeGallery()
    private let panel = NSSelectorFromString("webView:runOpenPanelWithParameters:initiatedByFrame:completionHandler:")

    init() {
        screen = PageScreen(role: TelegramRole(cloud: freshMemory()), haptics: Still(), store: .nonPersistent(), calls: NoCalls(),
                            outside: { _ in }, paste: { nil }, offer: { _, _, _ in }, gallery: gallery, studio: nil)
        screen.warm(origin: URL(string: "http://127.0.0.1:8903/")!, telegram: false)
    }

    private func say(_ kind: JSON) { screen.bridge?.receive(from: "page", "pick", ["kind": kind]) }

    @available(iOS 18.4, *) @Test func `медиатека — только на просьбу о фото, и только на неё`() async throws {
        #expect(!screen.responds(to: panel) && screen.responds(to: #selector(UIViewController.viewDidLoad)))
        say("photos")
        #expect(screen.responds(to: panel) && screen.web?.uiDelegate === screen)
        for other in ["docs", "camera", "audioFile", nil] as [JSON] {
            say("photos"); say(other)
            #expect(!screen.responds(to: panel))
        }
        say("photos")
        try await Task.sleep(for: .seconds(0.6))
        say("photos")                                                       // нажал ещё раз: прежний срок не обрывает новый
        try await Task.sleep(for: .seconds(0.6))
        #expect(screen.responds(to: panel))
        try await Task.sleep(for: .seconds(0.8))
        #expect(!screen.responds(to: panel) && gallery.log.isEmpty)
    }

    @available(iOS 18.4, *) @Test func `вместе — только снимки, ролик — один`() {
        func item(_ types: UTType...) -> NSItemProvider {
            let item = NSItemProvider()
            for type in types { item.registerDataRepresentation(for: type, visibility: .all) { $0(Data(), nil); return nil } }
            return item
        }
        let photo = item(.heic), live = item(.quickTimeMovie, .jpeg), film = item(.quickTimeMovie)
        #expect(!PhoneGallery.hasStrayVideo([photo]) && !PhoneGallery.hasStrayVideo([film]) && !PhoneGallery.hasStrayVideo([photo, live, photo]))
        #expect(PhoneGallery.hasStrayVideo([photo, film]) && PhoneGallery.hasStrayVideo([film, film]))
    }

    @Test func `страницу закрыли — выбирать не для кого`() {
        let before = gallery.closed
        screen.close()
        #expect(gallery.closed == before + 1)
    }

    private final class FakeGallery: Gallery {
        var log: [Bool] = [], closed = 0
        func open(many: Bool, over screen: UIViewController, _ done: @escaping ([URL]?) -> Void) { log.append(many); done(nil) }
        func attach(_ clip: Clip, over screen: UIViewController, _ done: @escaping (Parcel) -> Void) { done(Parcel(text: clip.text)) }
        func warm() {}
        func close() { closed += 1 }
    }

    private final class Still: Haptics {
        func warm() {}
        func play(_ feel: Feel, _ strength: Double) {}
        func allowWhileRecording() {}
    }
}

struct FeelTests {
    @Test func `девять видов страницы и сила`() {
        let haptics = Played()
        for feel in Feel.allCases { haptics.play(["k": .string(feel.rawValue)]) }
        haptics.play(["k": "soft", "i": 0.4])
        haptics.play(["k": "нет такого"])
        haptics.play(.null)
        #expect(Feel.allCases.count == 9)
        #expect(haptics.list.map(\.0) == Feel.allCases + [.soft] && haptics.list.map(\.1) == Array(repeating: 1, count: 9) + [0.4])
    }

    private final class Played: Haptics {
        var list: [(Feel, Double)] = []
        func warm() {}
        func play(_ feel: Feel, _ strength: Double) { list.append((feel, strength)) }
        func allowWhileRecording() {}
    }
}

struct DocumentTests {
    @Test(arguments: [("Счёт №5.pdf", "Счёт №5.pdf"), ("../../тайна", "тайна"), ("a/b\\c:d", "a b c d"), ("", "Файл"), ("...", "Файл"), ("две\nстроки.txt", "две строки.txt")])
    func `имя файла`(name: String, clean: String) {
        let place = Documents.place(name)
        #expect(place.lastPathComponent == clean)
        #expect(place.path().hasPrefix(FileManager.default.temporaryDirectory.path()))
        try? FileManager.default.removeItem(at: place.deletingLastPathComponent())
    }
}

struct PlaceTests {
    @Test func `куда вернуть после перезагрузки`() {
        typealias Place = Shell.Place
        #expect(Place().wish == nil && Place(isTeamOpen: false, room: "r1", tab: "calls").wish == nil)
        #expect(Place(isTeamOpen: true, room: "r1", tab: "calls").wish == ["room": "r1"])
        #expect(Place(isTeamOpen: true, tab: "contacts").wish == ["tab": "contacts"])
        #expect(Place(isTeamOpen: true).wish == ["tab": "chats"])                   // прежняя страница вкладку не называет
    }
}
