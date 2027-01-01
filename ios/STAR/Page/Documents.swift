import UIKit
import WebKit

/// Файлы со страницы: «Поделиться», «Сохранить», скачанное — всё через системный лист телефона.
final class Documents: NSObject, WKDownloadDelegate {
    /// Отдать готовый файл человеку. Папка файла после этого не нужна.
    typealias Offer = (_ file: URL, _ screen: UIViewController) -> Void

    private let offer: Offer
    private var taken: [WKDownload: (file: URL, screen: UIViewController)] = [:]

    init(offer: @escaping Offer) { self.offer = offer }

    /// Страница отдала сам файл: `{name, mime, data}`, данные в base64.
    func share(_ data: JSON, from screen: UIViewController) {
        guard let bytes = data["data"].string.flatMap({ Data(base64Encoded: $0, options: .ignoreUnknownCharacters) }), !bytes.isEmpty else { return }
        let file = Self.place(data["name"].string ?? "")
        guard (try? bytes.write(to: file)) != nil else { return }
        offer(file, screen)
    }

    /// Страница назвала адрес: скачать и отдать.
    func save(_ url: URL, name: String, from screen: UIViewController) {
        Task {
            guard let (found, _) = try? await URLSession.star.download(from: url) else { return }
            let file = Self.place(name)
            guard (try? FileManager.default.moveItem(at: found, to: file)) != nil else { return }
            offer(file, screen)
        }
    }

    /// Страница начала обычное скачивание (`<a download>`, файл из чата).
    func take(_ download: WKDownload, from screen: UIViewController) {
        download.delegate = self
        taken[download] = (URL(fileURLWithPath: "/"), screen)
    }

    func download(_ download: WKDownload, decideDestinationUsing response: URLResponse, suggestedFilename name: String,
                  completionHandler: @escaping @MainActor (URL?) -> Void) {
        let file = Self.place(name)
        taken[download]?.file = file
        completionHandler(file)
    }

    func downloadDidFinish(_ download: WKDownload) {
        guard let (file, screen) = taken.removeValue(forKey: download) else { return }
        offer(file, screen)
    }

    func download(_ download: WKDownload, didFailWithError error: any Error, resumeData: Data?) { taken[download] = nil }

    /// Лист телефона: сохранить, отправить, открыть в другом приложении.
    static func sheet(_ file: URL, _ screen: UIViewController) {
        let sheet = UIActivityViewController(activityItems: [file], applicationActivities: nil)
        sheet.completionWithItemsHandler = { _, _, _, _ in forget(file) }
        sheet.popoverPresentationController?.sourceView = screen.view
        screen.top.present(sheet, animated: true)
    }

    private nonisolated static let shelf = FileManager.default.temporaryDirectory.appending(path: "файлы")

    /// Страница читает выбранное, когда отправляет, поэтому сразу файл не убрать. Вчерашнее уже не нужно никому.
    /// WebKit на каждый отданный файл делает ещё и свою копию рядом и сам её не убирает.
    nonisolated static func tidy(before day: Date = .now - 24 * 3600) {
        let disk = FileManager.default
        let own = (try? disk.contentsOfDirectory(at: shelf, includingPropertiesForKeys: [.creationDateKey])) ?? []
        let web = (try? disk.contentsOfDirectory(at: disk.temporaryDirectory, includingPropertiesForKeys: [.creationDateKey])) ?? []
        for folder in own + web.filter({ $0.lastPathComponent.hasPrefix("WKFileUploadPanel") })
        where (try? folder.resourceValues(forKeys: [.creationDateKey]))?.creationDate ?? day < day {
            try? disk.removeItem(at: folder)
        }
    }

    /// Файл со своей папкой.
    nonisolated static func forget(_ file: URL) { try? FileManager.default.removeItem(at: file.deletingLastPathComponent()) }

    /// Своя папка на каждый файл: имя остаётся таким, каким его увидит человек.
    nonisolated static func place(_ name: String) -> URL {
        let folder = shelf.appending(path: UUID().uuidString)
        try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        let clean = name.components(separatedBy: CharacterSet(charactersIn: "/\\:\0").union(.newlines)).joined(separator: " ")
            .trimmingCharacters(in: CharacterSet(charactersIn: ". "))
        return folder.appending(path: clean.isEmpty ? "Файл" : String(clean.suffix(120)))
    }
}
