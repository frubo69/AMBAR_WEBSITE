import UIKit
import UserNotifications

final class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?
    private var shell: Shell? { (UIApplication.shared.delegate as? AppDelegate)?.shell }

    func scene(_ scene: UIScene, willConnectTo session: UISceneSession, options: UIScene.ConnectionOptions) {
        guard let scene = scene as? UIWindowScene else { return }
        let window = TouchWindow(windowScene: scene)
        window.overrideUserInterfaceStyle = .dark
        window.backgroundColor = Look.backdrop
        window.tintColor = Look.gold
        window.onTouch = { [weak self] in self?.shell?.phone.haptics.warm() }
        window.rootViewController = shell?.root ?? CoverScreen()
        window.makeKeyAndVisible()
        self.window = window
        if let response = options.notificationResponse, response.actionIdentifier == UNNotificationDefaultActionIdentifier {
            shell?.tapped(response.notification.request.content.threadIdentifier)
        }
        #if STAND
        Stand.shared?.connect(window)
        #endif
    }

    func sceneWillEnterForeground(_ scene: UIScene) {
        #if STAND
        if Stand.shared != nil { return }               // на стенде «на экране» и «в кармане» решает мак
        #endif
        shell?.appear()
    }

    func sceneDidEnterBackground(_ scene: UIScene) {
        #if STAND
        if Stand.shared != nil { return }
        #endif
        shell?.disappear()
    }
}

/// Окно, которое узнаёт о касании раньше страницы: к её «отклик!» мотор уже разбужен.
final class TouchWindow: UIWindow {
    var onTouch: () -> Void = {}

    override func sendEvent(_ event: UIEvent) {
        if event.type == .touches, event.allTouches?.contains(where: { $0.phase == .began }) == true { onTouch() }
        super.sendEvent(event)
    }
}
