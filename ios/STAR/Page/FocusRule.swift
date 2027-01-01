import WebKit

/// Поднимать ли клавиатуру, когда страница выбрала поле. Сам WebKit поднимает её только от касания: поле, выбранное из
/// кода, молчит, а следующее касание чего угодно вдруг её вызывает. Ответ свайпом просит её сразу, при записи ей не место.
final class FocusRule: NSObject {
    enum Way: Int { case usual, raise, never }

    var isBarred: () -> Bool = { false }
    private var asked = -Double.infinity

    /// Страница сейчас выберет поле и ждёт клавиатуру. Пока страницы не касались, о выбранном поле WebKit молчит:
    /// он помнит его до первого касания.
    func ask(for web: WKWebView?) {
        asked = ProcessInfo.processInfo.systemUptime
        if !isBarred() { web?.becomeFirstResponder() }
    }

    var way: Way {
        if isBarred() { return .never }
        return ProcessInfo.processInfo.systemUptime - asked < 0.5 ? .raise : .usual
    }

    /// Место для правила у WebKit закрытое: если его не станет, клавиатура просто будет вести себя как раньше.
    func rule(_ web: WKWebView) {
        let set = NSSelectorFromString("_setInputDelegate:")
        if web.responds(to: set) { web.perform(set, with: self) }
    }

    @objc(_webView:decidePolicyForFocusedElement:)
    private func policy(_ web: WKWebView, _ element: NSObject) -> Int { way.rawValue }
}
