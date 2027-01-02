import UIKit
import VisionKit

/// «Сканировать документ»: листы снимает система, а в чат уходит один PDF.
final class Scan: NSObject, VNDocumentCameraViewControllerDelegate {
    private let done: (URL?) -> Void
    /// Пока экран открыт, держит себя сам: система помнит его слабо.
    private var own: Scan?

    /// Умеет ли это телефон.
    static var isPossible: Bool { VNDocumentCameraViewController.isSupported }

    init(_ done: @escaping (URL?) -> Void) { self.done = done }

    func open(over screen: UIViewController) {
        guard Self.isPossible else { return finish(nil) }
        let camera = VNDocumentCameraViewController()
        camera.delegate = self
        own = self
        screen.present(camera, animated: true)
    }

    private func finish(_ file: URL?) {
        done(file)
        own = nil
    }

    func documentCameraViewController(_ camera: VNDocumentCameraViewController, didFinishWith scan: VNDocumentCameraScan) {
        let pages = (0..<scan.pageCount).map(scan.imageOfPage)
        camera.dismiss(animated: true)
        Task { finish(await Self.bind(pages, Documents.place(Self.name(.now)))) }
    }

    func documentCameraViewControllerDidCancel(_ camera: VNDocumentCameraViewController) {
        camera.dismiss(animated: true)
        finish(nil)
    }

    func documentCameraViewController(_ camera: VNDocumentCameraViewController, didFailWithError error: any Error) {
        let screen = camera.presentingViewController
        camera.dismiss(animated: true) { if AVAccess.isClosed, let screen { AVAccess.explain(over: screen) } }
        finish(nil)
    }

    nonisolated static func name(_ day: Date) -> String {
        let clock = DateFormatter()
        clock.locale = Locale(identifier: "ru_RU")
        clock.dateFormat = "d MMM yyyy HH-mm"
        return "Скан " + clock.string(from: day) + ".pdf"
    }

    /// Листы — в один PDF. Больше 2000 точек по длинной стороне читать не помогает, а весит вчетверо.
    @concurrent nonisolated static func bind(_ pages: [UIImage], _ place: URL, side: Double = 2000) async -> URL? {
        let sheets = pages.compactMap { page -> UIImage? in
            let scale = min(1, side / max(page.size.width * page.scale, page.size.height * page.scale))
            let size = CGSize(width: (page.size.width * page.scale * scale).rounded(), height: (page.size.height * page.scale * scale).rounded())
            guard size.width > 0, size.height > 0 else { return nil }
            let look = UIGraphicsImageRendererFormat()
            look.scale = 1
            look.opaque = true
            let small = UIGraphicsImageRenderer(size: size, format: look).image { _ in page.draw(in: CGRect(origin: .zero, size: size)) }
            // Снимок кладётся в PDF сжатым: иначе лист весил бы мегабайты.
            return small.jpegData(compressionQuality: 0.72).flatMap(UIImage.init(data:))
        }
        guard !sheets.isEmpty else { return nil }
        // Ширина листа — как у А4 в точках печати.
        let book = UIGraphicsPDFRenderer(bounds: CGRect(x: 0, y: 0, width: 595, height: 842)).pdfData { pen in
            for sheet in sheets {
                let bounds = CGRect(x: 0, y: 0, width: 595, height: (595 * sheet.size.height / sheet.size.width).rounded())
                pen.beginPage(withBounds: bounds, pageInfo: [:])
                sheet.draw(in: bounds)
            }
        }
        return (try? book.write(to: place)) == nil ? nil : place
    }
}
