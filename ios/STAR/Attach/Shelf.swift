import Photos
import UIKit

/// Медиатека телефона: альбомы и маленькие картинки к ним.
@available(iOS 18.4, *)
final class Shelf {
    /// Альбом глазами сетки: новое — первым, как в «Фото».
    nonisolated struct Album: Sendable {
        let name: String
        let place: PHAssetCollection?
        let found: PHFetchResult<PHAsset>
        static let empty = Album(name: "Недавние", place: nil, found: PHFetchResult<PHAsset>())
        var count: Int { found.count }

        /// Верх альбома тот же: перерисовывать нечего.
        func looks(like other: Album) -> Bool {
            guard name == other.name, count == other.count, place?.localIdentifier == other.place?.localIdentifier else { return false }
            return (0..<min(20, count)).allSatisfy {
                self[$0].localIdentifier == other[$0].localIdentifier && self[$0].modificationDate == other[$0].modificationDate
            }
        }

        subscript(index: Int) -> PHAsset { found.object(at: found.count - 1 - index) }

        func index(of asset: PHAsset) -> Int? {
            let at = found.index(of: asset)
            return at == NSNotFound ? nil : found.count - 1 - at
        }
    }

    enum Access { case unknown, full, some, none }

    /// Сама медиатека. Тесты подставляют свою: настоящая, стоит её тронуть, задаёт человеку вопрос.
    struct Source {
        var access: () -> Access = {
            switch PHPhotoLibrary.authorizationStatus(for: .readWrite) {
            case .notDetermined: .unknown
            case .authorized: .full
            case .limited: .some
            default: .none
            }
        }
        var ask: () async -> Void = { _ = await PHPhotoLibrary.requestAuthorization(for: .readWrite) }
        var recents: () async -> Album = { await Shelf.recents() }
        var watch: (any PHPhotoLibraryChangeObserver, _ isOn: Bool) -> Void = { who, isOn in
            isOn ? PHPhotoLibrary.shared().register(who) : PHPhotoLibrary.shared().unregisterChangeObserver(who)
        }
    }

    let source: Source
    var access: Access { source.access() }
    var isOpen: Bool { access == .full || access == .some }

    private lazy var images: PHCachingImageManager = {
        let images = PHCachingImageManager()
        images.allowsCachingHighQualityImages = false
        return images
    }()
    /// «Недавние», найденные заранее, и первый экран картинок к ним: шторка поднимается уже с фото.
    private(set) var recent = Album.empty

    init(_ source: Source = Source()) { self.source = source }

    func warm() {
        guard isOpen else { return }
        Task {
            keep(await source.recents())
            let scale = UITraitCollection.current.displayScale, side = AttachLayout.side(in: UIScreen.main.bounds.width) * max(1, scale)
            prepare((0..<min(14, recent.count)).map { recent[$0] }, side: side)
        }
    }

    func keep(_ album: Album) { recent = album }

    /// «Недавние» — всё, что есть, в том порядке, в каком попало в телефон. В большой медиатеке поиск не мгновенный.
    @concurrent static func recents() async -> Album {
        let all = PHAssetCollection.fetchAssetCollections(with: .smartAlbum, subtype: .smartAlbumUserLibrary, options: nil).firstObject
        return Album(name: "Недавние", place: all, found: all.map { PHAsset.fetchAssets(in: $0, options: kinds) } ?? PHAsset.fetchAssets(with: kinds))
    }

    @concurrent static func album(_ place: PHAssetCollection, _ name: String) async -> Album {
        Album(name: name, place: place, found: PHAsset.fetchAssets(in: place, options: kinds))
    }

    /// Остальные альбомы, где что-то есть: сначала системные, потом свои.
    @concurrent static func others() async -> [Album] {
        // Системные называем сами: телефон назвал бы их на своём языке.
        let smart: [(PHAssetCollectionSubtype, String)] = [
            (.smartAlbumFavorites, "Избранное"), (.smartAlbumVideos, "Видео"), (.smartAlbumSelfPortraits, "Селфи"),
            (.smartAlbumLivePhotos, "Live Photos"), (.smartAlbumPanoramas, "Панорамы"), (.smartAlbumScreenshots, "Снимки экрана"),
        ]
        var places = smart.compactMap { kind, name in
            PHAssetCollection.fetchAssetCollections(with: .smartAlbum, subtype: kind, options: nil).firstObject.map { ($0, name) }
        }
        PHAssetCollection.fetchAssetCollections(with: .album, subtype: .any, options: nil).enumerateObjects { place, _, _ in
            places.append((place, place.localizedTitle ?? "Альбом"))
        }
        return places.map { Album(name: $1, place: $0, found: PHAsset.fetchAssets(in: $0, options: kinds)) }.filter { $0.count > 0 }
    }

    /// Только то, что умеет чат.
    private nonisolated static var kinds: PHFetchOptions {
        let wish = PHFetchOptions()
        wish.predicate = NSPredicate(format: "mediaType == %d OR mediaType == %d", PHAssetMediaType.image.rawValue, PHAssetMediaType.video.rawValue)
        return wish
    }

    /// Картинка для клетки. Сначала придёт грубая, что лежит под рукой, потом чёткая — с тем же обработчиком.
    @discardableResult
    func thumb(_ asset: PHAsset, side: Double, _ show: @escaping (UIImage) -> Void) -> PHImageRequestID {
        images.requestImage(for: asset, targetSize: CGSize(width: side, height: side), contentMode: .aspectFill, options: Self.quick) { image, _ in
            guard let image else { return }
            MainActor.assumeIsolated { show(image) }
        }
    }

    func forget(_ request: PHImageRequestID) { images.cancelImageRequest(request) }

    func prepare(_ assets: [PHAsset], side: Double) {
        images.startCachingImages(for: assets, targetSize: CGSize(width: side, height: side), contentMode: .aspectFill, options: Self.quick)
    }

    func release(_ assets: [PHAsset], side: Double) {
        images.stopCachingImages(for: assets, targetSize: CGSize(width: side, height: side), contentMode: .aspectFill, options: Self.quick)
    }

    func releaseAll() { if isOpen { images.stopCachingImagesForAllAssets() } }

    /// Снимок на весь экран.
    func whole(_ asset: PHAsset, size: CGSize, _ show: @escaping (UIImage, _ isFinal: Bool) -> Void) -> PHImageRequestID {
        let wish = PHImageRequestOptions()
        wish.deliveryMode = .opportunistic
        wish.isNetworkAccessAllowed = true
        return images.requestImage(for: asset, targetSize: size, contentMode: .aspectFit, options: wish) { image, info in
            guard let image else { return }
            let isDraft = info?[PHImageResultIsDegradedKey] as? Bool ?? false
            MainActor.assumeIsolated { show(image, !isDraft) }
        }
    }

    /// Готовый снимок одним ответом — для правки.
    func base(_ asset: PHAsset) async -> CGImage? {
        let wish = PHImageRequestOptions()
        wish.deliveryMode = .highQualityFormat
        wish.resizeMode = .exact
        wish.isNetworkAccessAllowed = true
        let long = Double(max(asset.pixelWidth, asset.pixelHeight, 1)), scale = min(1, Develop.screen / long)
        let size = CGSize(width: Double(asset.pixelWidth) * scale, height: Double(asset.pixelHeight) * scale)
        let image: UIImage? = await withCheckedContinuation { go in
            images.requestImage(for: asset, targetSize: size, contentMode: .aspectFit, options: wish) { image, _ in go.resume(returning: image) }
        }
        guard let image else { return nil }
        guard image.imageOrientation != .up else { return image.cgImage }
        let form = UIGraphicsImageRendererFormat()
        form.scale = 1
        return UIGraphicsImageRenderer(size: size, format: form).image { _ in image.draw(in: CGRect(origin: .zero, size: size)) }.cgImage
    }

    private static let quick: PHImageRequestOptions = {
        let wish = PHImageRequestOptions()
        wish.deliveryMode = .opportunistic
        wish.resizeMode = .fast
        wish.isNetworkAccessAllowed = true
        return wish
    }()
}
