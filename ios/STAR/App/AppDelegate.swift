import UIKit

@main
final class AppDelegate: UIResponder, UIApplicationDelegate {
    private(set) var shell: Shell?

    func application(_ application: UIApplication,
                     didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]?) -> Bool {
        #if STAND
        // Тесты живут внутри приложения: само оно при этом стоит.
        if NSClassFromString("XCTestCase") != nil { return true }
        let shell = Stand.shell()
        #else
        let shell = Shell(.real())
        #endif
        self.shell = shell
        shell.wake()
        return true
    }

    func applicationWillTerminate(_ application: UIApplication) { shell?.end() }
}
