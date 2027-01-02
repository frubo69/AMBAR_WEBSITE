import Photos
import UIKit
import UniformTypeIdentifiers

/// Снимок или ролик: лежит в медиатеке или только что снят.
@available(iOS 18.4, *)
final class Item {
    enum Source { case asset(PHAsset), shot(URL) }

    let id: String
    let source: Source
    let isFilm: Bool
    /// Уйдёт файлом: не уменьшаем, пока помещается.
    private let isPaper: Bool
    /// Правки; с ними клетка и просмотр показывают `look`.
    private(set) var edit = Edit()
    private(set) var look: UIImage?
    private var work: Task<URL?, Never>?

    init(_ asset: PHAsset, isPaper: Bool = false) {
        id = asset.localIdentifier
        source = .asset(asset)
        isFilm = asset.mediaType == .video
        self.isPaper = isPaper
    }

    init(shot: URL, isFilm: Bool, isPaper: Bool = false) {
        id = shot.path(percentEncoded: false)
        source = .shot(shot)
        self.isFilm = isFilm
        self.isPaper = isPaper
    }

    var asset: PHAsset? {
        guard case .asset(let asset) = source else { return nil }
        return asset
    }

    /// Картинка только что снятого: у снимка из медиатеки её даёт `Shelf`.
    var poster: UIImage?

    /// Стороны снимка, как его видно.
    var size: CGSize {
        if let asset { return CGSize(width: asset.pixelWidth, height: asset.pixelHeight) }
        return poster?.size ?? CGSize(width: 3, height: 4)
    }

    /// Снимок без правок — для редактора: на экран больше не нужно.
    func base(_ shelf: Shelf) async -> CGImage? {
        switch source {
        case .asset(let asset): await shelf.base(asset)
        case .shot(let file): await Develop.open(file, side: Develop.screen)
        }
    }

    func film() async -> AVPlayerItem? {
        switch source {
        case .asset(let asset): await Export.player(asset)
        case .shot(let file): AVPlayerItem(url: file)
        }
    }

    func change(_ edit: Edit, look: UIImage?) {
        guard edit != self.edit else { return }
        self.edit = edit
        self.look = edit.isPlain ? nil : look
        forget()
    }

    /// Готовим заранее: пока человек выбирает и пишет подпись, файл уже уменьшается, и отправка не ждёт.
    func prepare() {
        guard work == nil else { return }
        let source = source, edit = edit, isPaper = isPaper
        work = Task {
            let whole: URL? = switch source {
            case .asset(let asset): await Export.file(asset)
            // Снятое может понадобиться ещё раз — с другими правками. Отдаём копию.
            case .shot(let shot): Export.twin(shot)
            }
            guard let whole, !Task.isCancelled else { return nil }
            if edit.isPlain { return isPaper && Slim.weight(whole) <= Slim.limit ? whole : await Slim.file(whole) }
            return await Develop.file(whole, edit)
        }
    }

    func file() async -> URL? {
        prepare()
        let file = await work?.value
        if file == nil { work = nil }                       // не вышло — в следующий раз с начала
        return file
    }

    /// Файл больше не нужен.
    func forget() {
        guard let old = work else { return }
        old.cancel()
        work = nil
        Task { if let file = await old.value { try? FileManager.default.removeItem(at: Export.shelf(of: file)) } }
    }
}

/// Что выбрано, по порядку.
@available(iOS 18.4, *)
final class Basket {
    static let limit = Parcel.most
    private let isPaper: Bool
    private(set) var items: [Item] = []
    /// Правки остаются и у снятых с выбора: передумал — вернул.
    private var known: [String: Item] = [:]

    init(isPaper: Bool = false) { self.isPaper = isPaper }

    var isFull: Bool { items.count >= Self.limit }

    func item(_ asset: PHAsset) -> Item {
        if let old = known[asset.localIdentifier] { return old }
        let new = Item(asset, isPaper: isPaper)
        known[new.id] = new
        return new
    }

    func known(_ asset: PHAsset) -> Item? { known[asset.localIdentifier] }

    /// Какой по счёту; 0 — не выбран.
    func order(_ id: String) -> Int { (items.firstIndex { $0.id == id } ?? -1) + 1 }

    /// Ответ — получилось ли: больше десяти не берём.
    @discardableResult func toggle(_ item: Item) -> Bool {
        if let at = items.firstIndex(where: { $0.id == item.id }) {
            items.remove(at: at)
            item.forget()
            return true
        }
        guard !isFull else { return false }
        items.append(item)
        item.prepare()
        return true
    }
}

/// Из медиатеки — в файл приложения.
nonisolated enum Export {
    /// Папка, которую `Documents` завёл под этот файл.
    static func shelf(of file: URL) -> URL {
        let folder = file.deletingLastPathComponent()
        return folder.lastPathComponent == "готово" ? folder.deletingLastPathComponent() : folder
    }

    @MainActor static func twin(_ file: URL) -> URL? {
        let place = Documents.place(file.lastPathComponent)
        return (try? FileManager.default.copyItem(at: file, to: place)) == nil ? nil : place
    }

    static func file(_ asset: PHAsset) async -> URL? {
        let parts = PHAssetResource.assetResources(for: asset)
        let name = ((parts.first?.originalFilename ?? "Фото") as NSString).deletingPathExtension
        return asset.mediaType == .video ? await film(asset, parts, name) : await photo(asset, name)
    }

    /// Снимок таким, каким его видно в «Фото», — с правками, сделанными там.
    private static func photo(_ asset: PHAsset, _ name: String) async -> URL? {
        let wish = PHImageRequestOptions()
        wish.version = .current
        wish.deliveryMode = .highQualityFormat
        wish.isNetworkAccessAllowed = true
        let (data, kind): (Data?, String?) = await withCheckedContinuation { go in
            PHImageManager.default().requestImageDataAndOrientation(for: asset, options: wish) { data, kind, _, _ in go.resume(returning: (data, kind)) }
        }
        guard let data, let type = kind.flatMap({ UTType($0) }) else { return nil }
        let place = await Documents.place(name).appendingPathExtension(for: type)
        return await write(data, place)
    }

    @MainActor static func player(_ asset: PHAsset) async -> AVPlayerItem? {
        let wish = PHVideoRequestOptions()
        wish.isNetworkAccessAllowed = true
        return await withCheckedContinuation { go in
            PHImageManager.default().requestPlayerItem(forVideo: asset, options: wish) { item, _ in
                go.resume(returning: item)
            }
        }
    }

    @concurrent private static func write(_ data: Data, _ place: URL) async -> URL? { (try? data.write(to: place)) == nil ? nil : place }

    private static func film(_ asset: PHAsset, _ parts: [PHAssetResource], _ name: String) async -> URL? {
        // Замедленное в «Фото» хранится быстрым: медленным его делает сборка на лету — её и берём.
        if asset.mediaSubtypes.contains(.videoHighFrameRate), let slow = await slow(asset, name) { return slow }
        guard let part = parts.first(where: { $0.type == .fullSizeVideo }) ?? parts.first(where: { $0.type == .video }) else { return nil }
        let kind = (part.originalFilename as NSString).pathExtension
        let place = await Documents.place(name + "." + (kind.isEmpty ? "mov" : kind))
        let wish = PHAssetResourceRequestOptions()
        wish.isNetworkAccessAllowed = true
        return (try? await PHAssetResourceManager.default().writeData(for: part, toFile: place, options: wish)) == nil ? nil : place
    }

    private static func slow(_ asset: PHAsset, _ name: String) async -> URL? {
        let wish = PHVideoRequestOptions()
        wish.isNetworkAccessAllowed = true
        wish.deliveryMode = .highQualityFormat
        nonisolated(unsafe) let work: AVAssetExportSession? = await withCheckedContinuation { go in
            PHImageManager.default().requestExportSession(forVideo: asset, options: wish, exportPreset: AVAssetExportPreset1280x720) { work, _ in
                nonisolated(unsafe) let work = work
                go.resume(returning: work)
            }
        }
        let place = await Documents.place(name + ".mp4")
        guard let work, (try? await work.export(to: place, as: .mp4)) != nil else { return nil }
        return place
    }
}
