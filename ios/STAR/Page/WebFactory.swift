import WebKit

/// Веб-вью, в котором страница ведёт себя как родной экран.
enum WebFactory {
    static func make(bridge: Bridge, telegram: Bool, store: WKWebsiteDataStore) -> WKWebView {
        let configuration = WKWebViewConfiguration()
        configuration.websiteDataStore = store
        configuration.allowsInlineMediaPlayback = true
        configuration.allowsPictureInPictureMediaPlayback = false
        configuration.mediaTypesRequiringUserActionForPlayback = []
        configuration.ignoresViewportScaleLimits = false
        configuration.userContentController.add(Weak(bridge), name: "star")
        configuration.userContentController.addUserScript(WKUserScript(source: Bridge.script(telegram: telegram),
                                                                       injectionTime: .atDocumentStart, forMainFrameOnly: true))
        fullRate(configuration.preferences)

        let web = WKWebView(frame: UIScreen.main.bounds, configuration: configuration)
        bridge.web = web
        // Страница прозрачная: под ней видео звонка, а до первой отрисовки — тёмный фон, а не белая вспышка.
        web.isOpaque = false
        web.backgroundColor = .clear
        web.underPageBackgroundColor = .clear
        web.scrollView.backgroundColor = .clear
        web.scrollView.contentInsetAdjustmentBehavior = .never
        web.scrollView.bounces = false
        web.scrollView.showsVerticalScrollIndicator = false
        web.scrollView.showsHorizontalScrollIndicator = false
        web.allowsLinkPreview = false
        // За клавиатурой следит приложение. WebKit, увидев её, сам прокручивает страницу к полю, и весь экран подпрыгивает.
        for name in [UIResponder.keyboardWillShowNotification, UIResponder.keyboardDidShowNotification,
                     UIResponder.keyboardWillHideNotification, UIResponder.keyboardDidHideNotification,
                     UIResponder.keyboardWillChangeFrameNotification, UIResponder.keyboardDidChangeFrameNotification] {
            NotificationCenter.default.removeObserver(web, name: name, object: nil)
        }
        web.allowsBackForwardNavigationGestures = false
        #if STAND
        web.isInspectable = true
        #endif
        return web
    }

    /// 120 кадров для страницы: WebKit на айфоне держит её около 60, пока не выключить эту настройку. Она закрытая —
    /// если в новой системе её не станет, просто останется как было. Экрану на 60 герц она вредит: WebKit считает его
    /// вдвое быстрее, пропускает каждый второй кадр, и выходит 30. Так же и в симуляторе.
    private static func fullRate(_ preferences: WKPreferences) {
        #if !targetEnvironment(simulator)
        guard UIScreen.main.maximumFramesPerSecond > 60 else { return }
        let list = NSSelectorFromString("_features"), set = NSSelectorFromString("_setEnabled:forFeature:")
        guard WKPreferences.responds(to: list), preferences.responds(to: set),
              let features = (WKPreferences.self as AnyObject).perform(list)?.takeUnretainedValue() as? [NSObject],
              let feature = features.first(where: { $0.value(forKey: "key") as? String == "PreferPageRenderingUpdatesNear60FPSEnabled" }),
              let method = preferences.method(for: set) else { return }
        typealias Setter = @convention(c) (AnyObject, Selector, ObjCBool, AnyObject) -> Void
        unsafeBitCast(method, to: Setter.self)(preferences, set, false, feature)
        #endif
    }

    /// Полоска «‹ › Готово» над клавиатурой: у родного поля ввода её нет. Проезд к полю: WebKit везёт к нему всю страницу,
    /// даже если поле и так видно, и закреплённые окна тем временем проваливаются — поле подкручивает сама страница.
    /// Заодно системное перетаскивание картинок — оно спорит с долгим нажатием страницы.
    static func plain(_ web: WKWebView) {
        guard let content = web.scrollView.subviews.first(where: { NSStringFromClass(type(of: $0)).hasPrefix("WKContent") }) else { return }
        for case let drag as UIDragInteraction in content.interactions { drag.isEnabled = false }
        guard let original = object_getClass(content) else { return }
        let name = "StarContentView"
        guard NSStringFromClass(original) != name else { return }
        if let ready = NSClassFromString(name) {
            object_setClass(content, ready)
        } else if let made = objc_allocateClassPair(original, name, 0) {
            let nothing: @convention(block) (AnyObject) -> AnyObject? = { _ in nil }
            class_addMethod(made, #selector(getter: UIResponder.inputAccessoryView), imp_implementationWithBlock(nothing), "@@:")
            let stay: @convention(block) (AnyObject) -> Void = { _ in }
            class_addMethod(made, NSSelectorFromString("_zoomToRevealFocusedElement"), imp_implementationWithBlock(stay), "v@:")
            objc_registerClassPair(made)
            object_setClass(content, made)
        }
    }

    /// Настройки веб-вью держат обработчик крепко, а он — веб-вью: без прослойки не освободился бы никто.
    private final class Weak: NSObject, WKScriptMessageHandler {
        weak var target: Bridge?
        init(_ target: Bridge) { self.target = target }
        func userContentController(_ controller: WKUserContentController, didReceive message: WKScriptMessage) {
            target?.userContentController(controller, didReceive: message)
        }
    }
}
