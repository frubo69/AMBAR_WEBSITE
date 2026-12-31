import UIKit

// Граница между двумя половинами приложения. Оболочка (страница, вход, соединение, уведомления, жизнь в фоне)
// знает о звонках только `Calls`; звонки знают об оболочке только `Wire` и `CallHost`. Всё — на главном потоке.

/// Соединение с сервером: одно на приложение, на экране и в кармане.
protocol Wire: AnyObject {
    /// Сервер нас узнал (пришёл `ready`), и соединение живо.
    var isUp: Bool { get }
    /// Уходит `{"t": t, …fields}`. Связи нет — сообщение пропадает.
    func send(_ t: String, _ fields: Fields)
    /// GET на наш сервер с нынешней подписью. Нужен для свежего пропуска: `/api/call/ice`.
    func get(_ path: String) async throws -> JSON
}

/// Что звонкам нужно от приложения.
protocol CallHost: AnyObject {
    /// Событие странице: `call {t, d}`. Пока страница спит, доставлять незачем — проснётся, получит `sync`.
    func emit(_ t: String, _ d: JSON)
    /// Страница попросила связь (`connect`): держать соединение под этим именем и в фоне.
    func engage(as name: String)
    /// Скрытый режим (`close`): связь закрыть, не звонить и ничего не показывать, пока связь снова не попросят.
    func disengage()
    /// Звук нужен звонку: тишина фона уступает. И обратно.
    func callBegan()
    func callEnded()
    /// На звонок не ответили: показать пропущенный.
    func missed(call id: String, name: String, at: Date)
    /// Экран приложения сейчас перед человеком.
    var isOnScreen: Bool { get }
}

/// Звонки глазами приложения.
protocol Calls: AnyObject {
    /// Всё, что прислал сервер, кроме `denied`: он дело соединения. `ready` — тоже сюда.
    func server(_ t: String, _ message: Fields)
    /// Соединение пропало.
    func wireWentDown()
    /// Команда страницы: `call {op, …}`. Среди них `connect`, `close`, `sync`, `layout`.
    func page(_ op: String, _ fields: Fields)
    /// Страница вернулась на экран: прислать ей полный снимок (`sync`).
    func sync()
    /// Идёт набор, вызов или разговор: страницу не перезагружать, соединение не менять.
    var isBusy: Bool { get }
    /// Кадры видео: слой под прозрачной страницей и слой над ней (касания проходят насквозь).
    var under: UIView { get }
    var over: UIView { get }
    /// Что внутри — для стенда и тестов.
    var state: JSON { get }
}
