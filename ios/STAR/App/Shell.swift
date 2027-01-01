import UIKit
import WebKit

/// Приложение целиком: кто вошёл, что на экране, жива ли связь. Страница, соединение, звонки и уведомления друг о друге
/// не знают — всё встречается здесь.
final class Shell {
    let phone: Phone
    let access: Access
    let root = RootScreen()
    let socket: Socket
    let notes: Notes
    private(set) var calls: any Calls = NoCalls()
    private(set) var page: PageScreen?
    private(set) var login: LoginScreen?
    private(set) var entry: Entry?
    private(set) var isOnScreen = false
    /// Что страница показывает из «Связи»: её чат на экране тревожить не должен.
    private(set) var place = Place()
    private var opening: Task<Void, Never>?
    /// Что открыть странице по нажатому уведомлению — когда она будет готова.
    private var wanted: JSON?
    private var hasAsked = false
    /// Когда страница падала: раз за разом подряд — дело не в случайности.
    private var crashes: [Date] = []

    struct Place: Equatable {
        var isTeamOpen = false
        var room: String?
        var tab: String?

        /// Как попросить страницу открыть это же место.
        var wish: JSON? {
            guard isTeamOpen else { return nil }
            return room.map { ["room": .string($0)] } ?? ["tab": .string(tab ?? "chats")]
        }
    }

    init(_ phone: Phone) {
        self.phone = phone
        let access = Access(vault: phone.vault, carry: phone.carry, later: phone.later)
        self.access = access
        socket = Socket(.init(
            url: { access.account?.base.socket("api/call/ws") },
            pass: access.pass(newerThan:),
            get: { path in
                guard let server = access.server else { throw Trouble.offline }
                return try await server.get(path, .tma(access.pass(newerThan: Socket.passLife)))
            },
            line: phone.line, later: phone.later, version: Bundle.main.version, width: Int(UIScreen.main.bounds.width)))
        notes = Notes(.init(
            centre: phone.centre,
            feed: { after in
                guard let server = access.server else { throw Trouble.offline }
                return try await server.post("api/app/feed", ["after": after], .tma(access.pass(newerThan: Socket.passLife)))
            },
            act: { action in
                guard let server = access.server else { throw Trouble.offline }
                _ = try await server.post("api/team/action", action, .tma(access.pass(newerThan: Socket.passLife)))
            },
            noted: { [socket] in socket.send("noted", ["at": $0]) },
            memory: phone.memory, later: phone.later))
        calls = phone.calls(socket, self)
        socket.onMessage = { [weak self] in self?.heard($0, $1) }
        socket.onDown = { [weak self] in self?.calls.wireWentDown() }
        socket.onGone = { [weak self] in self?.close("Доступ закрыт") }
        phone.reach.watch { [weak self] alive in self?.networkChanged(alive) }
        notes.isSeen = { [weak self] room in
            guard let self else { return false }
            return isOnScreen && place.isTeamOpen && place.room == room
        }
        phone.centre.onTap = { [weak self] in self?.tapped($0) }
        phone.refresh.register { [weak self] in await self?.refresh() }
        phone.haptics.allowWhileRecording()
    }

    /// Процесс поднялся — на экран или в фоне. Кто просил держать связь, тому поднимаем сразу, не дожидаясь страницы.
    func wake() {
        settle()
        guard access.account != nil, promise.isOn else { return }
        notes.start()
        socket.start(as: promise.name)
        // Подняла система, а не человек: раз уж проснулись, остаёмся жить в кармане.
        phone.later.after(2) { [weak self] in self?.stayAwake() }
    }

    /// Система разбудила сверить новое.
    private func refresh() async {
        guard isEngaged else { return }
        socket.check()
        await notes.refresh()
    }

    /// Приложение смахивают: ни позвонить, ни написать на этот телефон больше нельзя.
    func end() { notes.farewell() }

    // MARK: - на экране и в кармане

    func appear() {
        guard !isOnScreen else { return }
        isOnScreen = true
        phone.silence.rest()
        socket.here = true
        socket.check()
        notes.returned()
        if place.isTeamOpen, let room = place.room { notes.opened(room) }
        entry?.check()
        guard access.account != nil else { return showLogin(nil) }
        guard let page, page.web != nil else { return open() }
        page.bridge?.push("here", ["on": true])
        page.back()
        calls.sync()
        if page.curtain.hasFailed || access.isStale && !calls.isBusy && !page.isRecording { return open() }
        openWanted()
        ask()
    }

    func disappear() {
        guard isOnScreen else { return }
        page?.bridge?.push("here", ["on": false])
        page?.rest()
        isOnScreen = false
        // Договорить с сервером успеем, даже если держать связь не просили.
        let task = UIApplication.shared.beginBackgroundTask()
        phone.later.after(5) { UIApplication.shared.endBackgroundTask(task) }
        socket.here = false
        stayAwake()
    }

    /// В кармане, а связь просили — не даём себя усыпить.
    private func stayAwake() {
        guard !isOnScreen, isEngaged else { return }
        phone.silence.keep()
        phone.refresh.schedule()
    }

    private func networkChanged(_ alive: Bool) {
        guard alive else { return socket.check() }
        socket.isUp ? socket.check() : socket.hurry()
        if isOnScreen, page?.curtain.hasFailed == true { open() }
    }

    // MARK: - сервер и уведомления

    private func heard(_ t: String, _ message: Fields) {
        switch t {
        case "ready": notes.news()                          // пока связи не было, могли написать
        case "team": notes.team(unread: message["unread"]?.int ?? 0, rings: message["ring"]?.isTrue ?? false)
        default: break
        }
        calls.server(t, message)
    }

    /// Нажали уведомление. На холодном старте система может сказать об этом дважды — откроем один раз.
    func tapped(_ thread: String) {
        guard !thread.isEmpty else { return }
        wanted = thread == Notes.calls ? ["calls": 1] : ["room": .string(thread)]
        openWanted()
    }

    private func openWanted() {
        guard isOnScreen, opening == nil, let wanted, let page, !page.curtain.hasFailed, let bridge = page.bridge, bridge.isReady else { return }
        self.wanted = nil
        bridge.push("open", wanted)
    }

    /// Один раз за запуск и только когда человек уже видит страницу.
    private func ask() {
        guard isOnScreen, isEngaged, !hasAsked, page?.bridge?.isReady == true else { return }
        hasAsked = true
        Task {
            await phone.ask()
            notes.news()
        }
    }

    // MARK: - страница

    private func open() {
        guard let account = access.account else { return showLogin(nil) }
        login = nil
        entry = nil
        // Страницу открываем заново — человек окажется там же, где был.
        if wanted == nil { wanted = place.wish }
        place = Place()
        let page = page ?? makePage()
        self.page = page
        root.show(page)
        page.warm(origin: account.base, telegram: !account.isTrial)
        opening?.cancel()
        opening = Task {
            do {
                let pass = account.isTrial ? "" : try await access.pass(newerThan: 0)
                guard !Task.isCancelled, let url = access.account?.page(pass: pass) else { return }
                page.load(url)
            } catch let trouble as Trouble where trouble.isGone {
                close("Доступ закрыт")
            } catch is CancellationError {
            } catch {
                if !Task.isCancelled { page.curtain.fail() }
            }
            if !Task.isCancelled { opening = nil }
        }
    }

    private func makePage() -> PageScreen {
        let page = PageScreen(role: TelegramRole(cloud: phone.memory), haptics: phone.haptics, store: phone.store(), calls: calls,
                              outside: phone.outside, paste: phone.paste, offer: phone.offer, gallery: phone.gallery, studio: phone.studio)
        page.onSend = { [weak self] in self?.pageSaid($0, $1) }
        page.isInCall = { [weak self] in self?.calls.isBusy ?? false }
        page.onRetry = { [weak self] in self?.open() }
        page.onCrash = { [weak self] in
            self?.crashed()
        }
        return page
    }

    private func crashed() {
        let now = phone.later.now
        crashes = crashes.filter { now.timeIntervalSince($0) < 30 } + [now]
        if crashes.count > 1 {                              // упала снова — туда же не возвращаем: мог уронить сам чат
            place = Place()
            wanted = nil
        }
        // В кармане страница не нужна: откроется, когда приложение снова окажется на экране.
        guard isOnScreen else { page?.close(); return }
        guard crashes.count < 4 else { page?.close(); page?.curtain.fail(); return }
        open()
    }

    private func pageSaid(_ type: String, _ data: JSON) {
        switch type {
        case "boot": place = Place()                        // новая страница ещё ничего не показывает
        case "call": calls.page(data["op"].string ?? "", data.fields ?? [:])
        case "ready":
            openWanted()
            ask()
        case "view":
            place = Place(isTeamOpen: data["team"].isTrue, room: data["room"].string, tab: data["tab"].string)
            if isOnScreen, place.isTeamOpen, let room = place.room { notes.opened(room) }
        case "session": choose(data)
        case "logout": leave()
        default: break
        }
    }

    /// Проба: человека выбрали на странице, он сменился или вышел.
    private func choose(_ data: JSON) {
        guard case .trial(_, _, let old, _) = access.account else { return }
        let who = data["who"].string ?? ""
        if who != old {
            calls.page("close", [:])
            disengage()
            notes.forget()
        }
        access.choose(who: who, name: data["name"].string ?? "", pass: data["init"].string ?? "")
    }

    // MARK: - вход и выход

    private func showLogin(_ reason: String?) {
        if let login { return login.show(.start(reason)) }
        let entry = Entry(server: access.server(at: Site.star), later: phone.later, device: Device.name)
        let login = LoginScreen()
        entry.onChange = { [weak self, weak login] stage in
            login?.show(stage)
            if case .start(.some) = stage { self?.phone.haptics.play(.error, 1) }
        }
        entry.onEnter = { [weak self] in self?.enter($0) }
        login.onTelegram = { [weak entry] in entry?.begin() }
        login.onCancel = { [weak entry] in entry?.cancel() }
        login.onOpen = { [weak self] in self?.phone.outside($0) }
        login.onLink = { [weak self] in self?.enterByLink() }
        login.show(.start(reason))
        self.entry = entry
        self.login = login
        root.show(login)
    }

    private func enter(_ account: Account) {
        phone.haptics.play(.success, 1)
        access.enter(account)
        open()
    }

    private func enterByLink() {
        guard let login, let text = phone.paste(), !text.isEmpty else { return refuse("В буфере нет ссылки") }
        guard let account = Account(link: text), case .trial(let base, let key, _, _) = account else { return refuse("Это не та ссылка") }
        Task {
            do {
                _ = try await access.server(at: base).post("enter", ["key": .string(key)])
                guard login === self.login else { return }
                enter(account)
            } catch Trouble.refused(status: 403, _, _) {
                refuse("Ссылка больше не работает")
            } catch {
                refuse(Entry.words(error))
            }
        }
    }

    private func refuse(_ text: String) {
        login?.show(.start(text))
        phone.haptics.play(.error, 1)
    }

    /// «Выйти» на странице: закрыть этот вход и на сервере.
    private func leave() {
        Log.page.notice("выход: страница попросила")
        access.quit()
        close(nil)
        settle()
    }

    private func settle() {
        let task = UIApplication.shared.beginBackgroundTask()
        Task {
            await access.settle()
            UIApplication.shared.endBackgroundTask(task)
        }
    }

    /// Стереть всё, что осталось от входа: на телефоне не должно остаться ни чатов, ни подписи.
    private func close(_ reason: String?) {
        opening?.cancel()
        opening = nil
        access.leave()
        let old = page
        page = nil
        wanted = nil
        place = Place()
        showLogin(reason)
        CATransaction.flush()                               // экран входа — сейчас же: уборки человек не ждёт
        Log.page.notice("экран входа показан")
        calls.page("close", [:])
        disengage()
        notes.forget()
        old?.role.forgetAll()
        old?.close()
        phone.store().removeData(ofTypes: WKWebsiteDataStore.allWebsiteDataTypes(), modifiedSince: .distantPast) {}
    }

    // MARK: - обещание держать связь

    /// Страница просила связь — держим и между запусками. Скрытый режим обещание снимает.
    private struct Promise: Codable {
        var isOn = false
        var name = ""
    }

    private var promise: Promise {
        get { phone.memory.data(forKey: "связь").flatMap { try? JSONDecoder().decode(Promise.self, from: $0) } ?? Promise() }
        set { phone.memory.set(try? JSONEncoder().encode(newValue), forKey: "связь") }
    }

    var isEngaged: Bool { promise.isOn }
}

extension Shell: CallHost {
    func emit(_ t: String, _ d: JSON) {
        guard isOnScreen else { return }
        page?.bridge?.push("call", ["t": .string(t), "d": d])
    }

    func engage(as name: String) {
        guard access.account != nil else { return }
        promise = Promise(isOn: true, name: name)
        notes.start()
        socket.here = isOnScreen
        socket.start(as: name)
        ask()
        stayAwake()                                         // страница догрузилась, когда телефон уже убрали
    }

    func disengage() {
        promise = Promise()
        socket.stop()
        notes.hush()
        phone.silence.rest()
        phone.refresh.cancel()
    }

    func callBegan() {
        phone.silence.yield()
        page?.putAway()                                     // шторка со скрепки держит камеру
    }
    func callEnded() {
        phone.silence.resume()
        phone.haptics.allowWhileRecording()                 // звонок настраивал звук телефона под себя
        if isOnScreen { page?.back() }
    }
    func missed(call id: String, name: String, at: Date) { notes.missed(id, from: name) }
}
