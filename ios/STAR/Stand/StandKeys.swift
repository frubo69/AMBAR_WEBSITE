#if STAND
import UIKit
import WebKit

/// Датчик клавиатуры стенда: скрытый вид на `keyboardLayoutGuide` и запись по кадрам — где край клавиатуры, где
/// страница и какие анимации висят на слоях веб-вью. `POST /do/keys {"on":true}` — начать, `{"on":false}` — отдать запись.
final class StandKeys: NSObject {
    private let probe = UIView()
    private var link: CADisplayLink?
    private var rows: [JSON] = []
    private weak var web: WKWebView?
    private var from = 0.0

    func start(in view: UIView, web: WKWebView?) {
        stop()
        self.web = web
        probe.isUserInteractionEnabled = false
        probe.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(probe)
        NSLayoutConstraint.activate([
            probe.topAnchor.constraint(equalTo: view.keyboardLayoutGuide.topAnchor), probe.heightAnchor.constraint(equalToConstant: 1),
            probe.leadingAnchor.constraint(equalTo: view.leadingAnchor), probe.widthAnchor.constraint(equalToConstant: 1),
        ])
        view.layoutIfNeeded()
        rows = []
        from = CACurrentMediaTime()
        for name in [UIResponder.keyboardWillShowNotification, UIResponder.keyboardDidShowNotification, UIResponder.keyboardWillHideNotification,
                     UIResponder.keyboardDidHideNotification, UIResponder.keyboardWillChangeFrameNotification, UIResponder.keyboardDidChangeFrameNotification] {
            NotificationCenter.default.addObserver(self, selector: #selector(noted), name: name, object: nil)
        }
        let link = CADisplayLink(target: self, selector: #selector(tick))
        link.add(to: .main, forMode: .common)
        self.link = link
    }

    @discardableResult func stop() -> JSON {
        link?.invalidate()
        link = nil
        NotificationCenter.default.removeObserver(self)
        probe.removeFromSuperview()
        return .array(rows)
    }

    @objc private func noted(_ note: Notification) {
        let info = note.userInfo ?? [:]
        let end = (info[UIResponder.keyboardFrameEndUserInfoKey] as? NSValue)?.cgRectValue ?? .zero
        rows.append(["событие": .string(note.name.rawValue.replacingOccurrences(of: "UIKeyboard", with: "").replacingOccurrences(of: "Notification", with: "")),
                     "мс": .number(ms), "верх": .number(end.minY), "время": .number(info[UIResponder.keyboardAnimationDurationUserInfoKey] as? Double ?? -1),
                     "кривая": .number(Double(info[UIResponder.keyboardAnimationCurveUserInfoKey] as? UInt ?? 99)), "эпоха": .number(Date().timeIntervalSince1970 * 1000),
                     "сцена": .number(Double(probe.window?.windowScene?.activationState.rawValue ?? 9))])
    }

    private var ms: Double { ((CACurrentMediaTime() - from) * 10000).rounded() / 10 }

    @objc private func tick(_ link: CADisplayLink) {
        let shown = probe.layer.presentation()?.position.y ?? probe.layer.position.y
        var row: Fields = ["мс": .number(ms), "край": .number((shown * 10).rounded() / 10), "модель": .number(probe.layer.position.y)]
        row["анимации"] = .array((probe.layer.animationKeys() ?? []).compactMap { probe.layer.animation(forKey: $0) }.map(Self.words))
        if let web {
            row["веб"] = Self.moving(web.layer, "веб")
            row["прокрутка"] = .number(web.scrollView.contentOffset.y)
        }
        rows.append(.object(row))
    }

    /// Всё, что движется под этим слоем: имя слоя и слова о его анимациях.
    private static func moving(_ layer: CALayer, _ name: String, _ depth: Int = 0) -> JSON {
        var found: [JSON] = []
        func walk(_ layer: CALayer, _ path: String, _ depth: Int) {
            let own = (layer.animationKeys() ?? []).compactMap { key in layer.animation(forKey: key).map { (key, $0) } }
            if !own.isEmpty {
                found.append([.string(path), .array(own.map { [.string($0.0), words($0.1)] })])
            }
            guard depth < 9 else { return }
            for next in layer.sublayers ?? [] {
                let kind = next.delegate.map { String(describing: type(of: $0)) } ?? String(describing: type(of: next))
                walk(next, path + "/" + kind, depth + 1)
            }
        }
        walk(layer, name, depth)
        return .array(found)
    }

    private static func words(_ animation: CAAnimation) -> JSON {
        var text = String(describing: type(of: animation))
        if let property = animation as? CAPropertyAnimation { text += " \(property.keyPath ?? "") add \(property.isAdditive)" }
        if let basic = animation as? CABasicAnimation { text += " \(basic.fromValue ?? "") → \(basic.toValue ?? "")" }
        if let spring = animation as? CASpringAnimation { text += " m \(spring.mass) k \(spring.stiffness) c \(spring.damping) v \(spring.initialVelocity) settle \(spring.settlingDuration)" }
        text += " dur \(animation.duration) begin \(animation.beginTime) speed \(animation.speed) fn \(String(describing: animation.timingFunction))"
        return .string(text)
    }
}
#endif
