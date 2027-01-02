import PhotosUI
import UIKit
import UniformTypeIdentifiers

/// Выбор фото и видео для чата. Что нужно, человек уже нажал на странице, поэтому второго меню — системного, «Медиатека,
/// Снять, Файлы» — нет: сразу медиатека.
protocol Gallery: AnyObject {
    /// Ответ ровно один: файлы, годные для отправки, или nil — передумали.
    func open(many: Bool, over screen: UIViewController, _ done: @escaping ([URL]?) -> Void)
    /// Скрепка чата: своя шторка с камерой, медиатекой и файлами. Ответ ровно один.
    func attach(_ clip: Clip, over screen: UIViewController, _ done: @escaping (Parcel) -> Void)
    /// Открыт чат: скрепку могут нажать в любой миг.
    func warm()
    /// Выбирать больше не для кого: страницы нет.
    func close()
}

/// Скрепка на странице: из неё шторка вырастает и в неё уходит.
struct Clip {
    /// Что уже набрано в поле — станет подписью.
    var text = ""
    /// Где скрепка стоит или встанет, когда уедет клавиатура, в точках окна. Нет — её на экране нет.
    var spot: () -> CGRect? = { nil }
    /// Она ещё едет туда: движения, которые надо добавить к своему.
    var rides: () -> [CAAnimation] = { [] }
    /// Пока шторка открыта, скрепки под ней не видно. Ответ — когда страница это нарисовала.
    var show: (Bool, @escaping () -> Void) -> Void = { _, drawn in drawn() }
    /// Цвета её кнопки и знака: тема чата бывает и светлой.
    var fill = UIColor(rgb: 0x242328), ink = UIColor(rgb: 0xFBFAFF)
    var feel: (Feel) -> Void = { _ in }
    /// Идёт звонок — камера занята.
    var isCameraBusy = false
    /// Что уже посылали: приходит со страницы, когда шторка уже открыта.
    var papers = Papers()
}

/// Медиатека телефона. Её показывает система, доступа к фото она не просит: приложение видит только выбранное.
@available(iOS 18.4, *)
final class PhoneGallery: NSObject, Gallery {
    private var done: (([URL]?) -> Void)?
    private var work: Task<Void, Never>?
    private weak var picker: PHPickerViewController?
    private weak var sheet: AttachScreen?
    private let makeLens: () -> any Lens
    private let shelf = Shelf()

    init(lens: @escaping () -> any Lens = { PhoneLens() }) { makeLens = lens }

    func warm() { if sheet == nil { shelf.warm() } }

    func attach(_ clip: Clip, over screen: UIViewController, _ done: @escaping (Parcel) -> Void) {
        close()
        let sheet = AttachScreen(clip, lens: clip.isCameraBusy ? nil : makeLens(), shelf: shelf)
        sheet.loadViewIfNeeded()
        sheet.onDone = done
        self.sheet = sheet
        screen.view.window?.endEditing(true)                // уезжает плавно: показ без анимации убрал бы клавиатуру рывком
        screen.present(sheet, animated: false)              // поднимется сама, с первого же кадра
        DispatchQueue.main.async { Documents.tidy() }
    }

    func open(many: Bool, over screen: UIViewController, _ done: @escaping ([URL]?) -> Void) {
        close()
        Documents.tidy()
        self.done = done
        var wish = PHPickerConfiguration()
        wish.filter = .any(of: [.images, .videos])
        wish.selectionLimit = many ? 10 : 1                 // столько фото помещается в альбом
        wish.selection = .ordered
        wish.preferredAssetRepresentationMode = .current    // уменьшаем сами: система перекодировала бы ролик целиком
        let picker = PHPickerViewController(configuration: wish)
        picker.delegate = self
        screen.present(picker, animated: true)
        picker.presentationController?.delegate = self
        self.picker = picker
    }

    func close() {
        picker?.dismiss(animated: false)
        sheet?.close()
        finish(nil)
    }

    private func finish(_ files: [URL]?) {
        work?.cancel()
        work = nil
        let done = done
        self.done = nil
        done?(files)
    }

    /// Всё выбранное в том же порядке. Чего телефон не отдал — снимок лежит в облаке, а сети нет, — то пропускаем.
    /// `asIs` — не уменьшать, пока помещается.
    static func take(_ chosen: [NSItemProvider], asIs: Bool = false) async -> [URL] {
        let loads = chosen.map { item in Task { await copy(item) } }
        var files: [URL] = []
        for load in loads {
            guard let file = await load.value, !Task.isCancelled else { continue }
            files.append(asIs && Slim.weight(file) <= Slim.limit ? file : await Slim.file(file))
        }
        return files
    }

    /// Правило страницы: вместе идут только снимки, ролик — один.
    static func hasStrayVideo(_ chosen: [NSItemProvider]) -> Bool {
        chosen.count > 1 && chosen.contains { type(of: $0)?.conforms(to: .image) == false }
    }

    /// Чем прислать. У «живого» фото есть и ролик: в чат идёт снимок.
    private static func type(of item: NSItemProvider) -> UTType? {
        let types = item.registeredContentTypes
        return types.first { $0.conforms(to: .image) } ?? types.first { $0.conforms(to: .movie) }
    }

    private static func copy(_ item: NSItemProvider) async -> URL? {
        guard let type = type(of: item) else { return nil }
        let name = (item.suggestedName ?? "").isEmpty ? "Фото" : item.suggestedName ?? ""
        let place = Documents.place(name).appendingPathExtension(for: type)
        return await withCheckedContinuation { go in
            _ = item.loadFileRepresentation(for: type) { found, _, _ in
                // Чужой файл живёт, пока мы здесь.
                go.resume(returning: found.flatMap { (try? FileManager.default.copyItem(at: $0, to: place)) == nil ? nil : place })
            }
        }
    }
}

@available(iOS 18.4, *)
extension PhoneGallery: PHPickerViewControllerDelegate, UIAdaptivePresentationControllerDelegate {
    func picker(_ picker: PHPickerViewController, didFinishPicking results: [PHPickerResult]) {
        guard !results.isEmpty else {
            picker.dismiss(animated: true)
            return finish(nil)
        }
        guard work == nil else { return }
        let chosen = results.map(\.itemProvider)
        // Говорим, пока медиатека открыта и выбор можно поправить.
        guard !Self.hasStrayVideo(chosen) else {
            return say("Видео отправьте отдельно", "Вместе можно отправить только фотографии.", over: picker) {}
        }
        // Медиатека остаётся на экране, пока выбранное не готово: ролик уменьшается несколько секунд.
        let cover = WaitCover(frame: picker.view.bounds)
        cover.onCancel = { [weak self] in self?.close() }
        picker.view.addSubview(cover)
        work = Task {
            let files = await Self.take(chosen)
            guard !Task.isCancelled else { return }
            work = nil
            guard files.count == chosen.count else { return missing(files, picker) }
            picker.dismiss(animated: true)
            finish(files)
        }
    }

    /// Смахнули вниз.
    func presentationControllerDidDismiss(_ presentationController: UIPresentationController) { finish(nil) }

    private func missing(_ files: [URL], _ picker: UIViewController) {
        say(files.isEmpty ? "Телефон не отдал выбранное" : "Телефон отдал не всё", "Снимок может лежать в iCloud. Проверьте интернет.", over: picker) { [weak self] in
            picker.dismiss(animated: true)
            self?.finish(files.isEmpty ? nil : files)
        }
    }

    private func say(_ title: String, _ text: String, over picker: UIViewController, _ then: @escaping () -> Void) {
        let box = UIAlertController(title: title, message: text, preferredStyle: .alert)
        box.addAction(UIAlertAction(title: "OK", style: .default) { _ in then() })
        picker.present(box, animated: true)
    }
}

/// «Подождите» поверх медиатеки. Быстрое кончается раньше, чем он успевает появиться.
private final class WaitCover: UIView {
    var onCancel: () -> Void = {}

    override init(frame: CGRect) {
        super.init(frame: frame)
        autoresizingMask = [.flexibleWidth, .flexibleHeight]
        let wheel = UIActivityIndicatorView(style: .large)
        wheel.color = .white
        wheel.startAnimating()
        var look = UIButton.Configuration.filled()
        look.title = "Отмена"
        look.baseBackgroundColor = UIColor(white: 0.23, alpha: 1)
        look.baseForegroundColor = .white
        look.cornerStyle = .capsule
        look.contentInsets = .init(top: 10, leading: 22, bottom: 10, trailing: 22)
        let cancel = UIButton(configuration: look, primaryAction: UIAction { [weak self] _ in self?.onCancel() })
        let stack = UIStackView(arrangedSubviews: [wheel, cancel])
        stack.axis = .vertical
        stack.alignment = .center
        stack.spacing = 22
        stack.isLayoutMarginsRelativeArrangement = true
        stack.directionalLayoutMargins = .init(top: 28, leading: 30, bottom: 22, trailing: 30)
        stack.backgroundColor = UIColor(white: 0.11, alpha: 1)
        stack.layer.cornerRadius = 26
        stack.layer.cornerCurve = .continuous
        stack.translatesAutoresizingMaskIntoConstraints = false
        addSubview(stack)
        NSLayoutConstraint.activate([stack.centerXAnchor.constraint(equalTo: centerXAnchor), stack.centerYAnchor.constraint(equalTo: centerYAnchor)])
        stack.alpha = 0
        UIView.animate(withDuration: 0.2, delay: 0.35, options: .allowUserInteraction) {
            stack.alpha = 1
            self.backgroundColor = UIColor(white: 0, alpha: 0.45)
        }
    }

    required init?(coder: NSCoder) { nil }
}
