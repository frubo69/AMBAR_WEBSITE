import Foundation

/// Страница STAR думает, что её открыл телеграм: спрашивает размеры и вырезы, просит окна, ссылки, хранилище.
/// Здесь — что ей отвечать. Чего телефон показать не может сам, делает `Hands`.
final class TelegramRole {
    protocol Hands: AnyObject {
        func reply(_ type: String, _ data: JSON)
        func measure() -> Measure
        func feel(_ feel: Feel, _ strength: Double)
        func ask(_ popup: Popup, _ answer: @escaping (String?) -> Void)
        func open(_ url: URL)
        func scan(_ title: String, _ found: @escaping (String?) -> Void)
        func stopScan()
        func hideKeyboard()
        func save(_ url: URL, name: String)
        var clipboard: String? { get }
    }

    /// Место, которое есть у страницы.
    struct Measure: Equatable {
        var width = 0.0, height = 0.0
        var top = 0.0, bottom = 0.0, left = 0.0, right = 0.0

        var viewport: JSON { ["width": .number(width), "height": .number(height), "is_state_stable": true, "is_expanded": true] }
        var safeArea: JSON { ["top": .number(top), "bottom": .number(bottom), "left": .number(left), "right": .number(right)] }
    }

    struct Popup: Equatable {
        struct Button: Equatable {
            enum Style { case plain, cancel, destructive }
            var id: String, text: String, style: Style
        }

        var title: String, message: String, buttons: [Button]

        init(_ data: JSON) {
            title = data["title"].string ?? ""
            message = data["message"].string ?? ""
            buttons = (data["buttons"].array ?? []).map { button in
                let text = button["text"].string ?? ""
                return switch button["type"].string {
                case "ok": Button(id: button["id"].string ?? "", text: "ОК", style: .plain)
                case "close": Button(id: button["id"].string ?? "", text: "Закрыть", style: .plain)
                case "cancel": Button(id: button["id"].string ?? "", text: "Отмена", style: .cancel)
                case "destructive": Button(id: button["id"].string ?? "", text: text, style: .destructive)
                default: Button(id: button["id"].string ?? "", text: text, style: .plain)
                }
            }
            if buttons.isEmpty { buttons = [Button(id: "", text: "ОК", style: .plain)] }
        }
    }

    static let theme: JSON = [
        "bg_color": "#000006", "secondary_bg_color": "#101020", "section_bg_color": "#101020", "header_bg_color": "#000006",
        "bottom_bar_bg_color": "#000006", "text_color": "#ede9e0", "hint_color": "#9896aa", "subtitle_text_color": "#9896aa",
        "link_color": "#c9a96e", "accent_text_color": "#c9a96e", "section_header_text_color": "#c9a96e",
        "button_color": "#c9a96e", "button_text_color": "#14100a", "destructive_text_color": "#e05555",
    ]

    private let cloud: UserDefaults
    weak var hands: (any Hands)?

    init(cloud: UserDefaults) { self.cloud = cloud }

    func received(_ type: String, _ data: JSON) {
        guard let hands else { return }
        let id = data["req_id"]
        switch type {
        case "web_app_request_viewport", "web_app_expand": hands.reply("viewport_changed", hands.measure().viewport)
        case "web_app_request_safe_area": hands.reply("safe_area_changed", hands.measure().safeArea)
        case "web_app_request_content_safe_area": hands.reply("content_safe_area_changed", Measure().safeArea)
        case "web_app_request_theme": hands.reply("theme_changed", ["theme_params": Self.theme])
        // Полный экран у нас и так: «уже раскрыто» добавило бы странице место под шапку телеграма, которой здесь нет.
        case "web_app_request_fullscreen": hands.reply("fullscreen_failed", ["error": "UNSUPPORTED"])
        case "web_app_hide_keyboard": hands.hideKeyboard()

        case "web_app_trigger_haptic_feedback":
            if let feel = Feel(telegram: data) { hands.feel(feel, 1) }

        case "web_app_open_popup":
            hands.ask(Popup(data)) { [weak hands] button in
                hands?.reply("popup_closed", button.map { ["button_id": .string($0)] } ?? [:])
            }
        case "web_app_open_link":
            if let url = data["url"].string.flatMap(URL.init(string:)) { hands.open(url) }
        case "web_app_open_tg_link":
            if let url = data["path_full"].string.flatMap({ URL(string: "https://t.me" + $0) }) { hands.open(url) }
        case "web_app_request_file_download":
            guard let url = data["url"].string.flatMap(URL.init(string:)), url.scheme == "https" || url.scheme == "http" else {
                return hands.reply("file_download_requested", ["status": "cancelled"])
            }
            hands.reply("file_download_requested", ["status": "downloading"])
            hands.save(url, name: data["file_name"].string ?? url.lastPathComponent)

        case "web_app_open_scan_qr_popup":
            hands.scan(data["text"].string ?? "") { [weak hands] text in
                if let text { hands?.reply("qr_text_received", ["data": .string(text)]) }
                else { hands?.reply("scan_qr_popup_closed", [:]) }
            }
        case "web_app_close_scan_qr_popup": hands.stopScan()
        case "web_app_read_text_from_clipboard":
            hands.reply("clipboard_text_received", ["req_id": id, "data": hands.clipboard.map(JSON.string) ?? .null])

        case "web_app_invoke_custom_method":
            hands.reply("custom_method_invoked", ["req_id": id, "result": stored(data["method"].string ?? "", data["params"])])
        case "web_app_device_storage_save_key":
            guard let key = data["key"].string else { break }
            cloud.set(data["value"].string, forKey: "device." + key)
            hands.reply("device_storage_key_saved", ["req_id": id])
        case "web_app_device_storage_get_key":
            let value = data["key"].string.flatMap { cloud.string(forKey: "device." + $0) }
            hands.reply("device_storage_key_received", ["req_id": id, "value": value.map(JSON.string) ?? .null])
        case "web_app_device_storage_clear":
            forget("device.")
            hands.reply("device_storage_cleared", ["req_id": id])

        // Чего здесь нет — говорим сразу: страница, не дождавшись ответа, ждала бы вечно.
        case "web_app_secure_storage_save_key", "web_app_secure_storage_get_key", "web_app_secure_storage_restore_key", "web_app_secure_storage_clear":
            hands.reply("secure_storage_failed", ["req_id": id, "error": "UNSUPPORTED"])
        case "web_app_check_location": hands.reply("location_checked", ["available": false])
        case "web_app_request_location": hands.reply("location_requested", ["available": false])
        case "web_app_biometry_get_info": hands.reply("biometry_info_received", ["available": false])
        case "web_app_start_accelerometer": hands.reply("accelerometer_failed", ["error": "UNSUPPORTED"])
        case "web_app_start_gyroscope": hands.reply("gyroscope_failed", ["error": "UNSUPPORTED"])
        case "web_app_start_device_orientation": hands.reply("device_orientation_failed", ["error": "UNSUPPORTED"])
        case "web_app_check_home_screen": hands.reply("home_screen_checked", ["status": "unsupported"])
        case "web_app_request_write_access": hands.reply("write_access_requested", ["status": "cancelled"])
        case "web_app_request_phone": hands.reply("phone_requested", ["status": "cancelled"])
        case "web_app_open_invoice": hands.reply("invoice_closed", ["slug": data["slug"], "status": "failed"])
        case "web_app_send_prepared_message": hands.reply("prepared_message_failed", ["error": "UNSUPPORTED"])
        case "web_app_set_emoji_status": hands.reply("emoji_status_failed", ["error": "UNSUPPORTED"])
        case "web_app_request_emoji_status_access": hands.reply("emoji_status_access_requested", ["status": "cancelled"])
        // Стрелку «назад» и кнопки страница рисует сама, поворота нет, закрывать нечего.
        default: break
        }
    }

    /// Хранилище телеграма (`CloudStorage`): здесь — память приложения.
    private func stored(_ method: String, _ params: JSON) -> JSON {
        switch method {
        case "saveStorageValue":
            guard let key = params["key"].string else { return false }
            cloud.set(params["value"].string, forKey: "cloud." + key)
            return true
        case "getStorageValues":
            let keys = (params["keys"].array ?? []).compactMap(\.string)
            return .object(Dictionary(keys.map { ($0, .string(cloud.string(forKey: "cloud." + $0) ?? "")) }, uniquingKeysWith: { $1 }))
        case "deleteStorageValues":
            for key in (params["keys"].array ?? []).compactMap(\.string) { cloud.removeObject(forKey: "cloud." + key) }
            return true
        case "getStorageKeys":
            return .array(cloud.dictionaryRepresentation().keys.filter { $0.hasPrefix("cloud.") }.sorted().map { .string(String($0.dropFirst(6))) })
        default: return .null
        }
    }

    /// Выход: всё, что страница складывала в телефон, — вон.
    func forgetAll() {
        forget("cloud.")
        forget("device.")
    }

    private func forget(_ prefix: String) {
        for key in cloud.dictionaryRepresentation().keys where key.hasPrefix(prefix) { cloud.removeObject(forKey: key) }
    }
}
