import UIKit

/// Держит один экран: вход или страницу. Смена — мягким проявлением.
final class RootScreen: UIViewController {
    private(set) var current: UIViewController?

    override var childForStatusBarStyle: UIViewController? { current }
    override var supportedInterfaceOrientations: UIInterfaceOrientationMask { .portrait }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = Look.backdrop
    }

    func show(_ next: UIViewController) {
        guard next !== current else { return }
        loadViewIfNeeded()
        let old = current
        current = next
        old?.willMove(toParent: nil)
        addChild(next)
        next.view.frame = view.bounds
        next.view.autoresizingMask = [.flexibleWidth, .flexibleHeight]
        view.addSubview(next.view)
        setNeedsStatusBarAppearanceUpdate()
        let finish = {
            next.didMove(toParent: self)
            old?.view.removeFromSuperview()
            old?.removeFromParent()
        }
        guard old != nil, view.window != nil else { return finish() }
        next.view.alpha = 0
        UIView.animate(withDuration: 0.25, delay: 0, options: .allowUserInteraction) { next.view.alpha = 1 } completion: { _ in finish() }
    }
}
