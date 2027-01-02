#if STAND
import UIKit

/// Связка ключей стенда: в памяти, а если велено помнить — в настройках.
final class StandVault: Vault {
    private let memory: UserDefaults?
    private var account: Account?
    var owed: [String] { didSet { memory?.set(owed, forKey: "выходы") } }

    init(_ memory: UserDefaults?) {
        self.memory = memory
        owed = memory?.stringArray(forKey: "выходы") ?? []
        account = memory?.data(forKey: "вход").flatMap { try? JSONDecoder().decode(Account.self, from: $0) }
    }

    func read() -> Account? { account }

    func write(_ account: Account) {
        self.account = account
        memory?.set(try? JSONEncoder().encode(account), forKey: "вход")
    }

    func erase() {
        account = nil
        memory?.removeObject(forKey: "вход")
    }

    /// Кто вошёл — без жетона и ключа.
    var summary: JSON {
        switch account {
        case .star(_, let name): ["вход": "star", "имя": .string(name)]
        case .trial(let base, _, let who, let name): ["вход": "проба", "база": .string(base.absoluteString), "кто": .string(who), "имя": .string(name)]
        case nil: .null
        }
    }
}

final class StandHaptics: Haptics {
    var played: [String] = []
    private(set) var warmed = 0, allowed = 0
    func warm() { warmed += 1 }
    func allowWhileRecording() { allowed += 1 }
    func play(_ feel: Feel, _ strength: Double) { played.append(strength == 1 ? feel.rawValue : "\(feel.rawValue) \(strength)") }
}

final class StandReach: Reach {
    private var changes: [@MainActor (Bool) -> Void] = []
    func watch(_ change: @escaping @MainActor (Bool) -> Void) { changes.append(change) }
    func change(_ alive: Bool) { changes.forEach { $0(alive) } }
}

/// Центр уведомлений стенда: ничего не показывает, а помнит, что показал бы телефон.
final class StandCentre: NoticeCentre {
    var onTap: (String) -> Void = { _ in }
    var onReply: (Reply) async -> Void = { _ in }
    var isPermitted = true
    private(set) var shown: [Notice] = []
    private(set) var count = 0
    private(set) var sounds = 0

    func isAllowed() async -> Bool { isPermitted }
    func ask() async {}
    func show(_ notice: Notice) async { showNow(notice) }

    func showNow(_ notice: Notice) {
        shown.removeAll { $0.id == notice.id }
        shown.append(notice)
        if notice.hasSound { sounds += 1 }
    }

    func remove(threads: Set<String>) async { shown.removeAll { threads.contains($0.thread) } }
    func removeAll() { shown = [] }
    func badge(_ count: Int) { self.count = count }

    static func words(_ notice: Notice) -> JSON {
        ["кто": .string(notice.title), "под": .string(notice.subtitle), "что": .string(notice.body), "чат": .string(notice.thread),
         "ответ": .bool(notice.canReply), "номер": .string(notice.id)]
    }
}

final class StandSilence: Silence {
    private var isKept = false, isYielded = false
    private let track: SilentTrack?
    init(_ track: SilentTrack?) { self.track = track }

    var state: String {
        if let track { return track.isPlaying ? "играет" : isYielded ? "уступила" : "нет" }
        return isYielded ? "уступила" : isKept ? "играет" : "нет"
    }
    func keep() { isKept = true; track?.keep() }
    func rest() { isKept = false; track?.rest() }
    func yield() { isYielded = true; track?.yield() }
    func resume() { isYielded = false; track?.resume() }
}

/// Медиатеку мака не трогаем: «выбраны» файлы, которые назвала команда `gallery`. Готовятся они по-настоящему.
final class StandGallery: Gallery {
    var files: [URL] = []
    var asked: [String] = []

    func open(many: Bool, over screen: UIViewController, _ done: @escaping ([URL]?) -> Void) {
        asked.append(many ? "много" : "один")
        let files = files
        guard !files.isEmpty, #available(iOS 18.4, *) else { return done(nil) }
        Task {
            var ready: [URL] = []
            for file in files {
                let place = Documents.place(file.lastPathComponent)
                try? FileManager.default.copyItem(at: file, to: place)
                ready.append(await Slim.file(place))
            }
            done(ready)
        }
    }

    /// На симуляторе шторка настоящая: медиатека у него своя, а вместо камеры — рисованная картинка. На маке — те же файлы
    /// по команде: в медиатеку мака не ходим.
    func attach(_ clip: Clip, over screen: UIViewController, _ done: @escaping (Parcel) -> Void) {
        asked.append("скрепка")
        #if targetEnvironment(simulator)
        if #available(iOS 18.4, *), files.isEmpty {
            return own.attach(clip, over: screen, done)
        }
        #endif
        open(many: true, over: screen) { done(Parcel(text: clip.text, files: $0 ?? [])) }
    }

    private var sheet: (any Gallery)?
    @available(iOS 18.4, *)
    private var own: any Gallery {
        if let sheet { return sheet }
        let new = PhoneGallery { StandLens() }
        sheet = new
        return new
    }
    func warm() {
        #if targetEnvironment(simulator)
        if #available(iOS 18.4, *) { own.warm() }
        #endif
    }
    func close() { sheet?.close() }
}

final class StandRefresh: Refresh {
    private(set) var state = "нет"
    private var work: () async -> Void = {}
    func register(_ work: @escaping () async -> Void) { self.work = work }
    func schedule() { state = "назначено" }
    func cancel() { state = "нет" }
    func run() async { await work() }
}

/// Звонки-заглушка: просит и отпускает связь, как настоящие, и записывает всё, что ей сказали.
final class StubCalls: Calls {
    let under = UIView(), over = UIView()
    private let wire: any Wire
    private unowned let host: any CallHost
    private var heard: [JSON] = [], ready: Fields = [:]
    var isBusy = false

    init(wire: any Wire, host: any CallHost) {
        self.wire = wire
        self.host = host
    }

    func server(_ t: String, _ message: Fields) {
        heard.append(["сервер": .string(t)])
        if t == "ready" {
            ready = message
            ready["ice"] = nil
        }
        host.emit(t, .object(message.filter { $0.key != "t" && $0.key != "ice" }))
    }

    func wireWentDown() {
        heard.append("обрыв")
        host.emit("offline", [:])
    }

    func page(_ op: String, _ fields: Fields) {
        heard.append(["страница": .string(op)])
        switch op {
        case "connect":
            host.engage(as: fields["as"]?.string ?? "")
            sync()
        case "close": host.disengage()
        case "sync": sync()
        default: break
        }
    }

    func sync() {
        heard.append("снимок")
        host.emit("sync", .object(ready.merging(["ready": .bool(wire.isUp), "call": .null, "micOk": true, "camPerm": true]) { $1 }))
    }

    var state: JSON { ["слышали": .array(heard), "занят": .bool(isBusy)] }
}
#endif
