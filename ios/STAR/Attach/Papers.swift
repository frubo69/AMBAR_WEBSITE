import UIKit

/// Ответ шторки. Закрыли — посылать нечего, но набранное не пропадает: `text` есть и тогда.
struct Parcel: Equatable {
    /// Больше за раз не посылаем: столько фото помещается в альбом.
    static let most = 10
    var text = ""
    /// Новые файлы: их загрузит страница.
    var files: [URL] = []
    /// Посланное раньше: уходит без загрузки.
    var again: [String] = []
    /// Снимки и ролики — файлами, а не картинками.
    var isPaper = false
    /// Подписи нет: набранное остаётся в поле чата.
    var isBare = false

    var isEmpty: Bool { files.isEmpty && again.isEmpty }
}

/// Файл, который уже есть в переписке.
nonisolated struct Paper: Hashable, Identifiable {
    let id, name: String
    let size: Int
    let time: Date

    init?(_ words: JSON) {
        guard let id = words["id"].string, let name = words["name"].string else { return nil }
        self.id = id
        self.name = name
        size = words["size"].int ?? 0
        time = Date(timeIntervalSince1970: (words["ts"].double ?? 0) / 1000)
    }

    /// Что написать на значке: «pdf», «docx».
    var kind: String {
        let kind = (name as NSString).pathExtension.lowercased()
        return kind.count > 5 ? "" : kind
    }

    /// Вес — как у сообщения в чате, и когда послан.
    var about: String { Self.weight(size) + " • " + Self.clock.string(from: time) }

    static func weight(_ size: Int) -> String {
        size < 1024 ? "\(size) Б" : size < 1_048_576 ? "\((size + 1023) / 1024) КБ" : String(format: "%.1f МБ", Double(size) / 1_048_576)
    }

    static let clock: DateFormatter = {
        let clock = DateFormatter()
        clock.locale = Locale(identifier: "ru_RU")
        clock.dateFormat = "d MMM yyyy 'в' HH:mm"
        return clock
    }()
}

/// Что показать на вкладках «Файл» и «Аудио». Страница присылает это, когда шторка уже открыта.
final class Papers {
    private(set) var sent: [Paper] = [], music: [Paper] = []
    var onChange: () -> Void = {}

    func take(_ words: JSON) {
        sent = words["files"].array?.compactMap(Paper.init) ?? []
        music = words["audio"].array?.compactMap(Paper.init) ?? []
        onChange()
    }
}

/// Значок файла: лист с загнутым углом и видом файла на нём.
enum PaperIcon {
    static let side = 40.0
    private static let fold = 12.0
    private static var drawn: [String: UIImage] = [:]

    static func image(_ kind: String) -> UIImage { keep(kind) { draw(colors(kind), word(kind)) } }

    static var music: UIImage {
        keep("♪") {
            let note = UIImage(systemName: "music.note", withConfiguration: UIImage.SymbolConfiguration(pointSize: 20, weight: .semibold))
            return draw(colors(""), note: note?.withTintColor(.white, renderingMode: .alwaysOriginal))
        }
    }

    private static func keep(_ name: String, _ make: () -> UIImage) -> UIImage {
        if let old = drawn[name] { return old }
        let new = make()
        drawn[name] = new
        return new
    }

    private static func colors(_ kind: String) -> [UIColor] {
        switch kind {
        case "pdf", "ppt", "pptx", "key": [UIColor(rgb: 0xF2787F), UIColor(rgb: 0xE2434B)]
        case "xls", "xlsx", "csv", "numbers": [UIColor(rgb: 0x8FD76B), UIColor(rgb: 0x53AE4A)]
        case "zip", "rar", "7z", "gz": [UIColor(rgb: 0xFBB055), UIColor(rgb: 0xEE7A45)]
        default: [UIColor(rgb: 0x68C8F8), UIColor(rgb: 0x2491EC)]
        }
    }

    /// Вид файла: длинный — мельче, чтобы поместился.
    private static func word(_ kind: String) -> NSAttributedString? {
        guard !kind.isEmpty else { return nil }
        let words = stride(from: 15.0, through: 9, by: -1).map { size in
            let plain = UIFont.systemFont(ofSize: size, weight: .bold)
            let font = plain.fontDescriptor.withDesign(.rounded).map { UIFont(descriptor: $0, size: size) } ?? plain
            return NSAttributedString(string: kind, attributes: [.font: font, .foregroundColor: UIColor.white])
        }
        return words.first { $0.size().width <= side - 7 } ?? words.last
    }

    /// С нотой — без загнутого угла: это не лист.
    private static func draw(_ colors: [UIColor], _ word: NSAttributedString? = nil, note: UIImage? = nil) -> UIImage {
        let whole = CGRect(x: 0, y: 0, width: side, height: side), edge = side - fold
        return UIGraphicsImageRenderer(size: whole.size).image { canvas in
            UIBezierPath(roundedRect: whole, cornerRadius: 11).addClip()
            if note == nil { shape([(0, 0), (edge, 0), (side, fold), (side, side), (0, side)]).addClip() }
            if let paint = CGGradient(colorsSpace: nil, colors: colors.map(\.cgColor) as CFArray, locations: nil) {
                canvas.cgContext.drawLinearGradient(paint, start: .zero, end: CGPoint(x: 0, y: side), options: [])
            }
            if let note { return note.draw(at: CGPoint(x: (side - note.size.width) / 2 - 1, y: (side - note.size.height) / 2)) }
            UIColor(white: 1, alpha: 0.48).setFill()
            let ear = UIBezierPath(roundedRect: CGRect(x: edge, y: -fold, width: fold * 2, height: fold * 2), cornerRadius: 2.2)
            ear.fill()
            if let word, let font = word.attribute(.font, at: 0, effectiveRange: nil) as? UIFont {
                word.draw(at: CGPoint(x: (side - word.size().width) / 2, y: 29.5 - font.ascender))
            }
        }
    }

    private static func shape(_ points: [(Double, Double)]) -> UIBezierPath {
        let path = UIBezierPath()
        for (index, point) in points.enumerated() {
            let place = CGPoint(x: point.0, y: point.1)
            index == 0 ? path.move(to: place) : path.addLine(to: place)
        }
        path.close()
        return path
    }
}
