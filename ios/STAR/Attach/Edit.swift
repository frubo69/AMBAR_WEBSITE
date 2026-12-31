import AVFoundation
import CoreImage
import CoreImage.CIFilterBuiltins
import ImageIO
import PencilKit
import UIKit
import UniformTypeIdentifiers

/// Правки снимка. Сам снимок не меняется: всё можно открыть заново и поправить.
nonisolated struct Edit: Equatable, Sendable {
    var crop = Crop()
    var tune = Tune()
    /// Рисунок в точках снимка до обрезки; длинная сторона — `Edit.paper`.
    var ink: Data?
    /// Отправить крупнее обычного.
    var isHD = false

    static let paper = 1000.0

    var isPlain: Bool { crop.isPlain && tune.isPlain && ink == nil && !isHD }
    /// Видно ли правку: «HD» на вид не влияет.
    var isInvisible: Bool { crop.isPlain && tune.isPlain && ink == nil }
}

/// Поворот, зеркало, наклон и рамка. Рамка — в долях длинной стороны снимка, от его середины, уже после поворота.
nonisolated struct Crop: Equatable, Sendable {
    var turns = 0                   // четверти по часовой
    var isFlipped = false
    var tilt = 0.0                  // радианы, до 45° в обе стороны
    var frame: CGRect?              // нет — весь снимок

    var isPlain: Bool { turns % 4 == 0 && !isFlipped && tilt == 0 && frame == nil }
    var angle: Double { Double(turns) * .pi / 2 + tilt }

    /// Из точек снимка (середина — ноль, вниз — плюс) в точки рамки.
    var turn: CGAffineTransform { CGAffineTransform(scaleX: isFlipped ? -1 : 1, y: 1).concatenating(CGAffineTransform(rotationAngle: angle)) }

    /// Рамка целиком внутри снимка, как бы его ни повернули: слишком большая уменьшается, вылезшая — отъезжает.
    func fit(_ box: CGRect, in size: CGSize) -> CGRect {
        let across = abs(cos(angle)), along = abs(sin(angle))
        let wide = (across * box.width + along * box.height) / 2, high = (along * box.width + across * box.height) / 2
        guard wide > 0, high > 0 else { return box }
        let shrink = min(1, size.width / 2 / wide, size.height / 2 / high)
        let middle = CGPoint(x: box.midX, y: box.midY).applying(turn.inverted())
        let roomX = max(0, size.width / 2 - wide * shrink), roomY = max(0, size.height / 2 - high * shrink)
        let new = CGPoint(x: min(max(middle.x, -roomX), roomX), y: min(max(middle.y, -roomY), roomY)).applying(turn)
        let width = box.width * shrink, height = box.height * shrink
        return CGRect(x: new.x - width / 2, y: new.y - height / 2, width: width, height: height)
    }

    /// На четверть против часовой — вместе с рамкой.
    mutating func turnLeft() {
        turns = (turns + 3) % 4
        frame = frame?.applying(CGAffineTransform(rotationAngle: -.pi / 2))
    }

    /// Зеркало — для того, кто смотрит: повёрнутый снимок тоже отражается слева направо.
    mutating func mirror() {
        isFlipped.toggle()
        turns = (4 - turns) % 4
        tilt = -tilt
        frame = frame.map { CGRect(x: -$0.maxX, y: $0.minY, width: $0.width, height: $0.height) }
    }

    /// Рамка для снимка этого размера, в его точках.
    func box(_ size: CGSize) -> CGRect {
        let long = max(size.width, size.height)
        if let frame { return CGRect(x: frame.minX * long, y: frame.minY * long, width: frame.width * long, height: frame.height * long) }
        let isSide = turns % 2 != 0
        let (width, height) = isSide ? (size.height, size.width) : (size.width, size.height)
        return CGRect(x: -width / 2, y: -height / 2, width: width, height: height)
    }
}

/// Свет и цвет, каждое от −1 до 1; у виньетки и резкости — от нуля.
nonisolated struct Tune: Equatable, Sendable {
    enum Dial: Int, CaseIterable, Sendable {
        case light, contrast, color, warmth, shadows, highlights, sharp, vignette

        var name: String {
            switch self {
            case .light: "Яркость"
            case .contrast: "Контраст"
            case .color: "Насыщенность"
            case .warmth: "Теплота"
            case .shadows: "Тени"
            case .highlights: "Света"
            case .sharp: "Резкость"
            case .vignette: "Виньетка"
            }
        }

        var symbol: String {
            switch self {
            case .light: "sun.max"
            case .contrast: "circle.lefthalf.filled"
            case .color: "drop"
            case .warmth: "thermometer.medium"
            case .shadows: "moon"
            case .highlights: "sun.min"
            case .sharp: "triangle"
            case .vignette: "circle.dashed"
            }
        }

        /// Бывает ли меньше нуля.
        var isTwoSided: Bool { self != .sharp && self != .vignette }
    }

    private var values = [Double](repeating: 0, count: Dial.allCases.count)
    subscript(dial: Dial) -> Double {
        get { values[dial.rawValue] }
        set { values[dial.rawValue] = min(1, max(dial.isTwoSided ? -1 : 0, newValue)) }
    }
    var isPlain: Bool { values.allSatisfy { $0 == 0 } }
}

/// Проявка: снимок и правки — в картинку или файл.
@available(iOS 18.4, *)
nonisolated enum Develop {
    static let dark = CIContext(options: [.cacheIntermediates: false])

    /// Цвет и свет. Порядок один и тот же и на экране, и в файле.
    static func tune(_ image: CIImage, _ tune: Tune) -> CIImage {
        guard !tune.isPlain else { return image }
        let whole = image.extent
        var image = image
        if tune[.light] != 0 {
            let step = CIFilter.exposureAdjust()
            step.inputImage = image
            step.ev = Float(tune[.light] * 1.1)
            image = step.outputImage ?? image
        }
        if tune[.shadows] != 0 || tune[.highlights] != 0 {
            let step = CIFilter.highlightShadowAdjust()
            step.inputImage = image
            step.shadowAmount = Float(tune[.shadows])
            step.highlightAmount = Float(1 + min(0, tune[.highlights]) * 0.9)
            image = step.outputImage ?? image
            if tune[.highlights] > 0 {
                let curve = CIFilter.toneCurve()
                let up = CGFloat(tune[.highlights] * 0.12)
                curve.inputImage = image
                curve.point0 = CGPoint(x: 0, y: 0)
                curve.point1 = CGPoint(x: 0.25, y: 0.25)
                curve.point2 = CGPoint(x: 0.5, y: 0.5 + up * 0.35)
                curve.point3 = CGPoint(x: 0.75, y: min(1, 0.75 + up))
                curve.point4 = CGPoint(x: 1, y: 1)
                image = curve.outputImage ?? image
            }
        }
        if tune[.contrast] != 0 || tune[.color] != 0 {
            let step = CIFilter.colorControls()
            step.inputImage = image
            step.contrast = Float(1 + tune[.contrast] * 0.35)
            step.saturation = Float(1 + tune[.color] * (tune[.color] > 0 ? 0.9 : 1))
            image = step.outputImage ?? image
        }
        if tune[.warmth] != 0 {
            let step = CIFilter.temperatureAndTint()
            step.inputImage = image
            step.neutral = CIVector(x: 6500, y: 0)
            step.targetNeutral = CIVector(x: 6500 - tune[.warmth] * 1900, y: 0)
            image = step.outputImage ?? image
        }
        if tune[.sharp] != 0 {
            let step = CIFilter.sharpenLuminance()
            step.inputImage = image
            step.sharpness = Float(tune[.sharp] * 1.4)
            step.radius = Float(max(whole.width, whole.height) / 1400 + 0.6)
            image = step.outputImage ?? image
        }
        if tune[.vignette] != 0 {
            let step = CIFilter.vignetteEffect()
            step.inputImage = image
            step.center = CGPoint(x: whole.midX, y: whole.midY)
            step.radius = Float(max(whole.width, whole.height) * 0.62)
            step.intensity = Float(tune[.vignette] * 0.95)
            step.falloff = 0.55
            image = step.outputImage ?? image
        }
        return image.cropped(to: whole)
    }

    /// Всё вместе: цвет, рисунок, поворот, рамка. `side` — длинная сторона того, что выйдет.
    static func render(_ source: CGImage, _ edit: Edit, side: Double) -> CGImage? {
        let size = CGSize(width: source.width, height: source.height)
        let box = edit.crop.box(size)
        guard box.width >= 1, box.height >= 1 else { return nil }
        let scale = min(1, side / max(box.width, box.height))
        let sheet = CGSize(width: max(1, (box.width * scale).rounded()), height: max(1, (box.height * scale).rounded()))
        var picture = source
        if !edit.tune.isPlain {
            guard let tuned = dark.createCGImage(tune(CIImage(cgImage: source), edit.tune), from: CGRect(origin: .zero, size: size)) else { return nil }
            picture = tuned
        }
        guard let ink = CGContext(data: nil, width: Int(sheet.width), height: Int(sheet.height), bitsPerComponent: 8, bytesPerRow: 0,
                                  space: CGColorSpace(name: CGColorSpace.displayP3) ?? CGColorSpaceCreateDeviceRGB(),
                                  bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue) else { return nil }
        ink.interpolationQuality = .high
        ink.setFillColor(CGColor(gray: 0, alpha: 1))
        ink.fill(CGRect(origin: .zero, size: sheet))
        // Дальше — вниз плюс, начало в левом верхнем углу, как у экрана.
        ink.translateBy(x: 0, y: sheet.height)
        ink.scaleBy(x: scale, y: -scale)
        ink.translateBy(x: -box.minX, y: -box.minY)
        ink.concatenate(edit.crop.turn)
        draw(picture, in: CGRect(x: -size.width / 2, y: -size.height / 2, width: size.width, height: size.height), ink)
        if let data = edit.ink, let drawing = try? PKDrawing(data: data) {
            // Рисунок лежит в своих точках: растягиваем до снимка. Чётко — потому что рисуем сразу в нужном размере.
            let long = max(size.width, size.height)
            let paper = CGRect(x: 0, y: 0, width: size.width / long * Edit.paper, height: size.height / long * Edit.paper)
            // В тёмной теме система подменила бы чёрное белым.
            var marks: UIImage?
            UITraitCollection(userInterfaceStyle: .light).performAsCurrent { marks = drawing.image(from: paper, scale: min(4, max(1, long * scale / Edit.paper))) }
            if let marks = marks?.cgImage { draw(marks, in: CGRect(x: -size.width / 2, y: -size.height / 2, width: size.width, height: size.height), ink) }
        }
        return ink.makeImage()
    }

    /// `CGContext` кладёт картинку вверх ногами, если ось смотрит вниз.
    private static func draw(_ picture: CGImage, in place: CGRect, _ ink: CGContext) {
        ink.saveGState()
        ink.translateBy(x: place.minX, y: place.maxY)
        ink.scaleBy(x: 1, y: -1)
        ink.draw(picture, in: CGRect(origin: .zero, size: place.size))
        ink.restoreGState()
    }

    /// Правят на картинке размером с экран: быстрее, а глазу хватает. В файл правки кладут уже на большом снимке.
    static let screen = 1800.0

    @concurrent static func open(_ file: URL, side: Double) async -> CGImage? { load(file, side: side) }
    @concurrent static func look(_ base: CGImage, _ edit: Edit) async -> CGImage? { render(base, edit, side: screen) }

    /// Черновик под пальцем.
    @concurrent static func draft(_ base: CGImage, _ edit: Edit, side: Double) async -> CGImage? { render(base, edit, side: side) }

    /// Первый кадр ролика.
    @concurrent static func frame(_ film: URL) async -> CGImage? {
        let maker = AVAssetImageGenerator(asset: AVURLAsset(url: film))
        maker.appliesPreferredTrackTransform = true
        maker.maximumSize = CGSize(width: screen, height: screen)
        return try? await maker.image(at: .zero).image
    }

    /// Снимок с диска нужного размера, стоя.
    static func load(_ file: URL, side: Double) -> CGImage? {
        guard let whole = CGImageSourceCreateWithURL(file as CFURL, nil) else { return nil }
        return CGImageSourceCreateThumbnailAtIndex(whole, 0, [
            kCGImageSourceCreateThumbnailFromImageAlways: true, kCGImageSourceCreateThumbnailWithTransform: true,
            kCGImageSourceThumbnailMaxPixelSize: side, kCGImageSourceShouldCacheImmediately: true,
        ] as CFDictionary)
    }

    /// Крупно, но в предел сервера: чем выше качество, тем тяжелее, поэтому спускаемся, пока не влезет.
    static let normal = 2560.0, large = 5000.0

    /// Готовый файл для отправки: новый лежит рядом с прежним, прежнего уже нет.
    @concurrent static func file(_ source: URL, _ edit: Edit) async -> URL? {
        let side = edit.isHD ? large : normal
        guard !Task.isCancelled, let picture = load(source, side: edit.isInvisible ? side : large) else { return nil }
        guard let ready = edit.isInvisible ? picture : render(picture, edit, side: side), !Task.isCancelled else { return nil }
        let place = source.deletingLastPathComponent().appending(path: source.deletingPathExtension().lastPathComponent + "-готово.jpg")
        for quality in edit.isHD ? [0.92, 0.85, 0.75, 0.6] : [0.86, 0.75] {
            guard save(ready, place, quality) else { return nil }
            if Slim.weight(place) <= Slim.limit { break }
        }
        try? FileManager.default.removeItem(at: source)
        let final = source.deletingPathExtension().appendingPathExtension("jpg")
        return (try? FileManager.default.moveItem(at: place, to: final)) == nil ? place : final
    }

    static func save(_ picture: CGImage, _ place: URL, _ quality: Double) -> Bool {
        guard let sheet = CGImageDestinationCreateWithURL(place as CFURL, UTType.jpeg.identifier as CFString, 1, nil) else { return false }
        CGImageDestinationAddImage(sheet, picture, [kCGImageDestinationLossyCompressionQuality: quality] as CFDictionary)
        return CGImageDestinationFinalize(sheet)
    }
}
