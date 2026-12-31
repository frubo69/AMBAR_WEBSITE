import AVFoundation
import CoreLocation
import ImageIO
import Testing
import UniformTypeIdentifiers
@testable import STAR

/// Фото и ролики перед отправкой: сервер берёт до десяти мегабайт. По одному: кодировщик видео у мака один на всех.
@Suite(.serialized, .timeLimit(.minutes(2))) struct SlimTests {
    @available(iOS 18.4, *) @Test func `тяжёлый снимок: 2560 точек, стоя, без места съёмки, имя прежнее`() async throws {
        let source = try photo("IMG_0042", .jpeg, width: 4000, height: 3000, turned: true)
        #expect(Slim.weight(source) > Slim.small)
        let ready = await Slim.file(source)
        #expect(ready.lastPathComponent == "IMG_0042.jpg")
        #expect(!FileManager.default.fileExists(atPath: source.path(percentEncoded: false)))
        let look = try looks(ready)
        #expect(look[kCGImagePropertyPixelWidth] as? Int == 1920 && look[kCGImagePropertyPixelHeight] as? Int == 2560)
        #expect(look[kCGImagePropertyOrientation] as? Int ?? 1 == 1 && look[kCGImagePropertyGPSDictionary] == nil)
    }

    @available(iOS 18.4, *) @Test func `лёгкий снимок и картинку не трогаем, HEIC — всегда`() async throws {
        let light = try photo("лёгкий", .jpeg, width: 300, height: 200)
        #expect(await Slim.file(light) == light && Slim.weight(light) > 0)
        let drawing = try photo("рисунок", .png, width: 900, height: 900)
        #expect(Slim.weight(drawing) > Slim.small)
        #expect(await Slim.file(drawing) == drawing)
        let apple = try photo("айфон", .heic, width: 300, height: 200)
        let ready = await Slim.file(apple)
        #expect(ready.pathExtension == "jpg" && Slim.weight(ready) > 0)
    }

    @available(iOS 18.4, *) @Test func `испорченный файл остаётся как есть`() async throws {
        for name in ["битый.jpg", "битый.heic", "битый.mov", "битый.mp4", "без вида", "битый.pdf"] {
            let file = Documents.place(name)
            try Data(repeating: 7, count: Slim.small + 1).write(to: file)
            #expect(await Slim.file(file) == file && Slim.weight(file) == Slim.small + 1)
        }
    }

    @available(iOS 18.4, *) @Test func `тяжёлый ролик помещается в предел и весь на месте`() async throws {
        let source = try await film("IMG_7", .mov, seconds: 3, bitrate: 60_000_000)
        #expect(Slim.weight(source) > Slim.limit)
        let ready = await Slim.file(source)
        #expect(ready.lastPathComponent == "IMG_7.mp4" && Slim.weight(ready) <= Slim.limit && Slim.weight(ready) > 0)
        #expect(!FileManager.default.fileExists(atPath: source.path(percentEncoded: false)))
        let asset = AVURLAsset(url: ready), length = try await asset.load(.duration).seconds
        let track = try #require(try await asset.loadTracks(withMediaType: .video).first)
        #expect(abs(length - 3) < 0.2)
        #expect(try await track.load(.formatDescriptions).map(\.mediaSubType) == [.h264])
    }

    @available(iOS 18.4, *) @Test(arguments: [(3.0, 720.0), (50, 540)]) func `ролик длиннее — кадр меньше, но весь и в предел`(seconds: Double, height: Double) async throws {
        let ready = await Slim.file(try await film("IMG_8", .mov, seconds: seconds, bitrate: 20_000_000, grain: 0.12))
        #expect(ready.lastPathComponent == "IMG_8.mp4" && Slim.weight(ready) <= Slim.limit && Slim.weight(ready) > Slim.limit / 5)
        let film = AVURLAsset(url: ready), track = try #require(try await film.loadTracks(withMediaType: .video).first)
        #expect(try await track.load(.naturalSize).height == height, "\(Slim.weight(ready)) байт")
        #expect(abs(try await film.load(.duration).seconds - seconds) < 0.5)
    }

    @Test func `вчерашние файлы убираются, сегодняшние — нет`() throws {
        let file = Documents.place("свежий"), old = Documents.place("вчерашний")
        for place in [file, old] { try Data("файл".utf8).write(to: place) }
        try FileManager.default.setAttributes([.creationDate: Date.now - 25 * 3600], ofItemAtPath: old.deletingLastPathComponent().path(percentEncoded: false))
        Documents.tidy()
        #expect(FileManager.default.fileExists(atPath: file.path(percentEncoded: false)))
        #expect(!FileManager.default.fileExists(atPath: old.path(percentEncoded: false)))
    }

    @Test func `копии, которые веб-вью делает из отданных файлов, убираются тоже, а чужое рядом — нет`() throws {
        let disk = FileManager.default, mark = UUID().uuidString
        let places = ["WKFileUploadPanel-\(mark)", "WKFileUploadPanel-свежая-\(mark)", "чужое-\(mark)"].map { disk.temporaryDirectory.appending(path: $0) }
        for place in places { try disk.createDirectory(at: place, withIntermediateDirectories: true) }
        defer { places.forEach { try? disk.removeItem(at: $0) } }
        for place in [places[0], places[2]] {
            try disk.setAttributes([.creationDate: Date.now - 25 * 3600], ofItemAtPath: place.path(percentEncoded: false))
        }
        Documents.tidy()
        #expect(places.map { disk.fileExists(atPath: $0.path(percentEncoded: false)) } == [false, true, true])
    }

    @available(iOS 18.4, *) @Test func `вес файла — с диска, а не прежний`() throws {
        let file = Documents.place("вес")
        for size in [10, 2000, 30] {
            try Data(repeating: 1, count: size).write(to: file)
            #expect(Slim.weight(file) == size)
        }
        #expect(Slim.weight(Documents.place("нет такого")) == 0)
    }

    @available(iOS 18.4, *) @Test func `короткий ролик: MP4 идёт как есть, MOV становится MP4`() async throws {
        let plain = try await film("a", .mp4, seconds: 0.5, bitrate: 1_000_000)
        #expect(await Slim.file(plain) == plain)
        let apple = try await film("b", .mov, seconds: 0.5, bitrate: 1_000_000)
        #expect(await Slim.file(apple).lastPathComponent == "b.mp4")
    }

    // MARK: - из чего проверять

    /// Шум: такой снимок и весит как настоящий.
    private func photo(_ name: String, _ kind: UTType, width: Int, height: Int, turned: Bool = false) throws -> URL {
        let file = Documents.place(name).appendingPathExtension(for: kind)
        let sheet = try #require(CGImageDestinationCreateWithURL(file as CFURL, kind.identifier as CFString, 1, nil))
        var notes: [CFString: Any] = [kCGImagePropertyGPSDictionary: [kCGImagePropertyGPSLatitude: 25.1, kCGImagePropertyGPSLatitudeRef: "N"]]
        if turned { notes[kCGImagePropertyOrientation] = 6 }
        CGImageDestinationAddImage(sheet, try noise(width, height), notes as CFDictionary)
        #expect(CGImageDestinationFinalize(sheet))
        return file
    }

    private func looks(_ file: URL) throws -> [CFString: Any] {
        let source = try #require(CGImageSourceCreateWithURL(file as CFURL, nil))
        return try #require(CGImageSourceCopyPropertiesAtIndex(source, 0, nil) as? [CFString: Any])
    }

    /// Ролик, похожий на снятый с рук: сплошной кадр, а по нему — зерно. `grain` 1 — один шум, и сжимать в нём нечего.
    private func film(_ name: String, _ kind: AVFileType, seconds: Double, bitrate: Int, grain: Double = 1) async throws -> URL {
        let file = Documents.place(name).appendingPathExtension(kind == .mov ? "mov" : "mp4")
        let writer = try AVAssetWriter(url: file, fileType: kind)
        let track = AVAssetWriterInput(mediaType: .video, outputSettings: [
            AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: 1280, AVVideoHeightKey: 720,
            AVVideoCompressionPropertiesKey: [AVVideoAverageBitRateKey: bitrate, AVVideoMaxKeyFrameIntervalKey: 10],
        ])
        let frames = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: track, sourcePixelBufferAttributes: [
            kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA, kCVPixelBufferWidthKey as String: 1280, kCVPixelBufferHeightKey as String: 720,
        ])
        writer.add(track)
        #expect(writer.startWriting())
        writer.startSession(atSourceTime: .zero)
        let sand = try noise(2560, 1440)
        for n in 0..<Int(seconds * 30) {
            while !track.isReadyForMoreMediaData {
                try #require(writer.status == .writing, "\(String(describing: writer.error))")
                try await Task.sleep(for: .milliseconds(5))
            }
            var made: CVPixelBuffer?
            CVPixelBufferPoolCreatePixelBuffer(nil, try #require(frames.pixelBufferPool), &made)
            let frame = try #require(made)
            CVPixelBufferLockBaseAddress(frame, [])
            let ink = try #require(CGContext(data: CVPixelBufferGetBaseAddress(frame), width: 1280, height: 720, bitsPerComponent: 8,
                                             bytesPerRow: CVPixelBufferGetBytesPerRow(frame), space: CGColorSpaceCreateDeviceRGB(),
                                             bitmapInfo: CGImageAlphaInfo.noneSkipFirst.rawValue | CGBitmapInfo.byteOrder32Little.rawValue))
            ink.setFillColor(gray: 0.45, alpha: 1)
            ink.fill(CGRect(x: 0, y: 0, width: 1280, height: 720))
            ink.setAlpha(grain)
            ink.draw(sand, in: CGRect(x: -(n * 397 % 1280), y: -(n * 211 % 720), width: 2560, height: 1440))
            CVPixelBufferUnlockBaseAddress(frame, [])
            #expect(frames.append(frame, withPresentationTime: CMTime(value: CMTimeValue(n), timescale: 30)))
        }
        track.markAsFinished()
        await writer.finishWriting()
        #expect(writer.status == .completed)
        return file
    }

    private func noise(_ width: Int, _ height: Int) throws -> CGImage {
        var bytes = [UInt8](repeating: 0, count: width * height * 4)
        arc4random_buf(&bytes, bytes.count)
        let ink = try #require(CGContext(data: &bytes, width: width, height: height, bitsPerComponent: 8, bytesPerRow: width * 4,
                                         space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue))
        return try #require(ink.makeImage())
    }
}
