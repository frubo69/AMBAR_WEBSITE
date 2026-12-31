import AVFoundation
import ImageIO
import UniformTypeIdentifiers

/// Снимки и ролики с айфона тяжелее, чем берёт сервер: минута видео — сотня мегабайт, а предел — десять. Готовим их до
/// страницы: в ней ролик не уменьшить, а большой снимок занял бы вчетверо больше памяти.
@available(iOS 18.4, *)
nonisolated enum Slim {
    static let limit = 10 * 1024 * 1024
    /// Те же числа, что у страницы (`slim` в team_ui/letters.js): длинная сторона и с какого веса уменьшать.
    static let side = 2560, small = 700 * 1024

    /// Файл, который можно отправлять: новый или тот же. Не вышло — тот же: что с ним не так, человеку скажет страница.
    @concurrent static func file(_ source: URL) async -> URL {
        guard let type = UTType(filenameExtension: source.pathExtension) else { return source }
        // PNG, GIF и WebP показывают все, а уменьшить их страница умеет сама. Остальное — HEIC, снимок без обработки — открывают не везде.
        let ready: URL? = if type.conforms(to: .movie) { await video(source) }
            else if !type.conforms(to: .image) || [.png, .gif, .webP].contains(type) { nil }
            else if type.conforms(to: .jpeg), weight(source) < small { nil }
            else { photo(source) }
        guard let ready else { return source }
        try? FileManager.default.removeItem(at: source)
        return ready
    }

    /// С диска, а не из памяти самой ссылки: по одному адресу мы пишем несколько размеров подряд.
    static func weight(_ file: URL) -> Int {
        (try? FileManager.default.attributesOfItem(atPath: file.path(percentEncoded: false)))?[.size] as? Int ?? 0
    }

    /// Снимок: до 2560 точек, стоя, как его видно в медиатеке. Место съёмки в новый файл не попадает.
    private static func photo(_ source: URL) -> URL? {
        let wish = [kCGImageSourceCreateThumbnailFromImageAlways: true, kCGImageSourceCreateThumbnailWithTransform: true,
                    kCGImageSourceThumbnailMaxPixelSize: side] as CFDictionary
        guard let place = place(source, "jpg"), let whole = CGImageSourceCreateWithURL(source as CFURL, nil),
              let picture = CGImageSourceCreateThumbnailAtIndex(whole, 0, wish),
              let sheet = CGImageDestinationCreateWithURL(place as CFURL, UTType.jpeg.identifier as CFString, 1, nil) else { return nil }
        CGImageDestinationAddImage(sheet, picture, [kCGImageDestinationLossyCompressionQuality: 0.86] as CFDictionary)
        guard CGImageDestinationFinalize(sheet) else { return nil }
        // Легче не стал — отправим прежний. Кроме HEIC: его открывают не везде.
        let isJPEG = UTType(filenameExtension: source.pathExtension)?.conforms(to: .jpeg) ?? false
        return isJPEG && weight(place) >= weight(source) ? nil : place
    }

    /// Ролик — целиком и в предел. H.264: его показывают все телефоны и браузеры.
    private static func video(_ source: URL) async -> URL? {
        let film = AVURLAsset(url: source)
        if weight(source) <= limit, UTType(filenameExtension: source.pathExtension) == .mpeg4Movie, await isPlain(film) { return nil }
        guard let place = place(source, "mp4"), let length = try? await film.load(.duration).seconds, length > 0 else { return nil }
        // Чем длиннее ролик, тем меньше бит на секунду. Кадр берём такой, чтобы на эти биты он не рассыпался на квадраты.
        let rate = Double(limit) * 8 / length
        for (size, least) in [(AVAssetExportPreset1280x720, 2_200_000.0), (AVAssetExportPreset960x540, 1_000_000),
                              (AVAssetExportPreset640x480, 140_000), (AVAssetExportPresetMediumQuality, 140_000)] where rate >= least {
            guard !Task.isCancelled, let work = AVAssetExportSession(asset: film, presetName: size) else { return nil }
            work.shouldOptimizeForNetworkUse = true
            work.metadataItemFilter = .forSharing()             // без места съёмки
            work.fileLengthLimit = Int64(limit) * 94 / 100      // под предел система подгоняет качество и промахивается на процент-другой
            try? FileManager.default.removeItem(at: place)
            guard (try? await work.export(to: place, as: .mp4)) != nil else { continue }
            if weight(place) <= limit { return place }
        }
        try? FileManager.default.removeItem(at: place)
        return nil
    }

    private static func isPlain(_ film: AVURLAsset) async -> Bool {
        guard let track = try? await film.loadTracks(withMediaType: .video).first, let kinds = try? await track.load(.formatDescriptions) else { return false }
        return kinds.allSatisfy { $0.mediaSubType == .h264 }
    }

    /// Рядом с прежним и под тем же именем.
    private static func place(_ source: URL, _ kind: String) -> URL? {
        let folder = source.deletingLastPathComponent().appending(path: "готово")
        guard (try? FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)) != nil else { return nil }
        return folder.appending(path: source.deletingPathExtension().lastPathComponent).appendingPathExtension(kind)
    }
}
