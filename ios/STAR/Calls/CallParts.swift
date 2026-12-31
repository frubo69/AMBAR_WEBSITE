import UIKit

extension CallEngine.Parts {
    /// Собственные части приложения: на телефоне — настоящие, на стенде — подставные.
    static var own: Self {
        #if STAND
        StandCalls.shared.parts
        #else
        Self(media: PhoneMedia(), screen: SystemScreen(CallKitSystem()), voice: PhoneVoice(), sounds: PhoneSounds(),
             ask: CallAlert.ask)
        #endif
    }
}

/// Свой вопрос вместо системного экрана — когда система в показе отказала, а приложение перед глазами.
enum CallAlert {
    static func ask(_ name: String, isOver: @escaping () -> Bool) async -> Bool? {
        let windows = UIApplication.shared.connectedScenes.compactMap { ($0 as? UIWindowScene)?.keyWindow }
        guard var host = windows.first?.rootViewController else { return nil }
        while let next = host.presentedViewController { host = next }

        var answer: Bool?
        let alert = UIAlertController(title: name, message: "Входящий звонок", preferredStyle: .alert)
        alert.addAction(UIAlertAction(title: "Отклонить", style: .destructive) { _ in answer = false })
        let take = UIAlertAction(title: "Ответить", style: .default) { _ in answer = true }
        alert.addAction(take)
        alert.preferredAction = take
        host.present(alert, animated: true)

        while answer == nil, !isOver() { try? await Task.sleep(for: .milliseconds(100)) }
        if answer == nil { alert.dismiss(animated: true) }
        return answer
    }
}
