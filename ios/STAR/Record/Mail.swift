import Foundation

/// Отправленные записи. Файл дописывается и уходит странице, пока человек уже пишет следующую, печатает или вышел из чата.
/// Отдаём по одному и по порядку: о двух сразу веб-вью не спросит. Имя файла — номер письма: чужую запись страница не возьмёт.
final class Mail {
    private final class Letter {
        let id: Int, make: () async -> URL?
        var file: URL?, tries = 0, offers = 0
        /// Не вышло, пока приложение было в кармане.
        var isDue = false
        init(id: Int, make: @escaping () async -> URL?) { (self.id, self.make) = (id, make) }
    }

    /// Странице: `file` — файл готов, забирай; `lost` — собрать его не вышло.
    private let tell: (JSON) -> Void
    private var letters: [Letter] = [], count = 0, turn = 0
    private var isAway = false
    /// Писем прибавилось или убавилось.
    var onChange: () -> Void = {}

    init(tell: @escaping (JSON) -> Void) { self.tell = tell }

    var isEmpty: Bool { letters.isEmpty }
    func file(_ id: Int) -> URL? { letters.first { $0.id == id }?.file }

    /// Номер следующего письма: под ним сообщение встаёт в ленту, под ним же придёт файл.
    func next() -> Int {
        count += 1
        return count
    }

    func send(_ id: Int, _ make: @escaping () async -> URL?) {
        let letter = Letter(id: id, make: make)
        letters.append(letter)
        onChange()
        write(letter)
    }

    /// Не вышло — ещё раз. В кармане сжать картинку могут и не дать: тогда — когда вернутся.
    private func write(_ letter: Letter) {
        letter.isDue = false
        letter.tries += 1
        Task {
            letter.file = await letter.make().map { Self.sign($0, letter.id) }
            guard letters.contains(where: { $0 === letter }) else { return }
            guard letter.file == nil else { return offer() }
            guard !isAway else { return letter.isDue = true }
            guard letter.tries > 1 else { return write(letter) }
            tell(["t": "lost", "id": .number(Double(letter.id))])
            drop(letter.id)
        }
    }

    private static func sign(_ file: URL, _ id: Int) -> URL {
        let own = file.deletingLastPathComponent().appending(path: "\(id).\(file.pathExtension)")
        return (try? FileManager.default.moveItem(at: file, to: own)) == nil ? file : own
    }

    /// Первое по очереди — странице. Не забрала — повторяем: выбор файла мог быть занят открытой скрепкой. В кармане она спит
    /// и услышит, когда проснётся. Молчит минуту на глазах у человека — такую уже не дозваться.
    private func offer() {
        turn += 1
        guard let first = letters.first, first.file != nil else { return }
        guard first.offers < 30 else { return drop(first.id) }
        if !isAway { first.offers += 1 }
        tell(["t": "file", "id": .number(Double(first.id))])
        let turn = turn
        DispatchQueue.main.asyncAfter(deadline: .now() + 2) { [weak self] in
            MainActor.assumeIsolated { if let self, turn == self.turn, !self.isAway { self.offer() } }
        }
    }

    /// Страница отозвалась: сейчас попросит сам файл.
    func heard() { letters.first?.offers = 0 }

    /// Страница забрала. Забирает каждое один раз; скажет дважды — второе ничего не меняет.
    func took(_ id: Int) {
        guard file(id) != nil else { return }
        drop(id)
        Task.detached(priority: .background) { Documents.tidy() }
    }

    private func drop(_ id: Int) {
        letters.removeAll { $0.id == id }
        onChange()
        offer()
    }

    func away() { isAway = true }

    func back() {
        guard isAway else { return }
        isAway = false
        letters.filter(\.isDue).forEach(write)
        offer()
    }

    /// Страница началась заново: о прежних сообщениях она не знает.
    func clear() {
        letters = []
        turn += 1
        onChange()
    }
}
