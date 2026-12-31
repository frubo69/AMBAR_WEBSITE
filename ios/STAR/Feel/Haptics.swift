import AVFAudio
import UIKit

/// Отклик телефона. Девять видов — те же, что у страницы.
enum Feel: String, CaseIterable, Sendable {
    case selection, light, medium, heavy, soft, rigid, success, warning, error

    /// То же словами телеграма: `web_app_trigger_haptic_feedback`.
    init?(telegram data: JSON) {
        switch data["type"].string {
        case "impact": self.init(rawValue: data["impact_style"].string ?? "")
        case "notification": self.init(rawValue: data["notification_type"].string ?? "")
        case "selection_change": self = .selection
        default: return nil
        }
    }
}

protocol Haptics: AnyObject {
    /// Палец коснулся экрана: мотор разбудить сейчас, чтобы удар пришёл в тот же миг, что и нажатие.
    func warm()
    func play(_ feel: Feel, _ strength: Double)
    /// Пока открыт микрофон, телефон глушит отклик, если не попросить иначе.
    func allowWhileRecording()
}

extension Haptics {
    func play(_ data: JSON) {
        guard let feel = data["k"].string.flatMap(Feel.init(rawValue:)) else { return }
        play(feel, data["i"].double ?? 1)
    }
}

final class TapticEngine: Haptics {
    private let selection = UISelectionFeedbackGenerator()
    private let notice = UINotificationFeedbackGenerator()
    private let impacts: [Feel: UIImpactFeedbackGenerator] = [
        .light: .init(style: .light), .medium: .init(style: .medium), .heavy: .init(style: .heavy),
        .soft: .init(style: .soft), .rigid: .init(style: .rigid),
    ]
    private var warmAt = -Double.infinity

    func warm() {
        // Разбуженный мотор ждёт секунду-другую, чаще будить незачем.
        let now = ProcessInfo.processInfo.systemUptime
        guard now - warmAt > 0.7 else { return }
        warmAt = now
        selection.prepare()
        notice.prepare()
        impacts.values.forEach { $0.prepare() }
    }

    func play(_ feel: Feel, _ strength: Double) {
        switch feel {
        case .selection:
            selection.selectionChanged()
            selection.prepare()
        case .success, .warning, .error:
            notice.notificationOccurred(feel == .success ? .success : feel == .warning ? .warning : .error)
            notice.prepare()
        case .light, .medium, .heavy, .soft, .rigid:
            impacts[feel]?.impactOccurred(intensity: min(1, max(0, strength)))
            impacts[feel]?.prepare()
        }
    }

    func allowWhileRecording() {
        do { try AVAudioSession.sharedInstance().setAllowHapticsAndSystemSoundsDuringRecording(true) } catch {
            Log.life.error("отклик при записи не разрешён: \((error as NSError).code)")
        }
    }
}
