import AVFoundation
import ImageIO
import PencilKit
import Photos
import Testing
import UIKit
import UniformTypeIdentifiers
@testable import STAR

// MARK: - шторка: место и движение

struct BerthTests {
    /// Большой айфон: числа сняты по записи владельца.
    private let big = Berth(size: CGSize(width: 440, height: 956), safe: UIEdgeInsets(top: 62, left: 0, bottom: 34, right: 0))
    private let small = Berth(size: CGSize(width: 375, height: 667), safe: UIEdgeInsets(top: 20, left: 0, bottom: 0, right: 0))

    @Test func `до середины и во весь рост`() {
        #expect(big.half == 310 && big.full == 68)
        #expect(big.frame(big.half) == CGRect(x: 5, y: 310, width: 430, height: 641))
        #expect(big.frame(big.full) == CGRect(x: 0, y: 68, width: 440, height: 888))
        #expect(small.half == 196 && small.full == 26)
    }

    @Test func `по дороге низ стоит, а ниже середины шторка едет целиком`() {
        for berth in [big, small] {
            for top in stride(from: berth.full, through: berth.half, by: 1) {
                let frame = berth.frame(top)
                #expect(frame.minY == top && frame.minX >= 0 && frame.minX <= 5)
                #expect(abs(frame.maxY - (berth.size.height - frame.minX)) < 0.001 && abs(frame.midX - berth.size.width / 2) < 0.001)
            }
            #expect(berth.frame(berth.half + 100).size == berth.frame(berth.half).size)
        }
    }

    @Test func `низ повторяет углы экрана, а без них — прямой`() {
        #expect(big.lowRound(big.full) == 62 && big.lowRound(big.half) == 57)
        #expect(small.lowRound(small.full) == 0 && small.lowRound(small.half) == 14)
    }
}

struct MorphTests {
    private static let springs = [Morph.openX, Morph.openY, Morph.openWidth, Morph.openHeight, Morph.shutX, Morph.shutY, Morph.shutWidth, Morph.shutHeight]

    @Test(arguments: 0..<8) func `углы считаем по той же пружине, что играет система`(index: Int) throws {
        let spring = Self.springs[index]
        let move = try #require(spring.move("position.x", 0, 1) as? CASpringAnimation)
        #expect(spring.at(0) == 0 && spring.at(-1) == 0 && abs(spring.at(2) - 1) < 0.001)
        for time in stride(from: 0.02, to: 0.5, by: 0.04) { #expect(abs(move.progress(time / move.duration) - spring.at(time)) < 0.001, "\(time)") }
    }

    @Test func `без перелёта — своя формула`() {
        let calm = Spring(speed: 20, calm: 1), near = Spring(speed: 20, calm: 0.9999)
        for time in [0.01, 0.05, 0.1, 0.3] { #expect(abs(calm.at(time) - near.at(time)) < 0.001) }
    }

    @Test func `угол не больше половины стороны, иначе углы сойдутся остриём`() {
        let clip = CGSize(width: 46, height: 46), sheet = CGSize(width: 430, height: 641)
        let up = Morph.round(open: clip, to: sheet), down = Morph.round(shut: sheet, to: clip)
        for (at, round) in up.enumerated() {
            let time = Double(at) * Morph.step
            #expect(round <= (46 + 384 * Morph.openWidth.at(time)) / 2 + 0.001 && round <= (46 + 595 * Morph.openHeight.at(time)) / 2 + 0.001)
        }
        #expect(up.first == 22.5 && up.max()! > 80 && up.last == 38)
        #expect(down.count == 17 && abs(down.last! - 23) < 2)                // пришла кругом размером со скрепку
    }
}

struct GridTests {
    private final class Shown: NSObject, UICollectionViewDataSource {
        let count: Int
        init(_ count: Int) { self.count = count }
        func collectionView(_ grid: UICollectionView, numberOfItemsInSection section: Int) -> Int { count }
        func collectionView(_ grid: UICollectionView, cellForItemAt path: IndexPath) -> UICollectionViewCell { grid.dequeueReusableCell(withReuseIdentifier: "x", for: path) }
    }

    private func laid(_ count: Int, _ check: (AttachLayout) -> Void) {
        let layout = AttachLayout(), shown = Shown(count)
        let grid = UICollectionView(frame: CGRect(x: 0, y: 0, width: 440, height: 600), collectionViewLayout: layout)
        grid.register(UICollectionViewCell.self, forCellWithReuseIdentifier: "x")
        grid.dataSource = shown
        grid.layoutIfNeeded()
        check(layout)
    }

    @Test func `камера вдвое выше, рядом по две, дальше по три`() {
        laid(12) { layout in
            #expect(layout.side == 146 && layout.frame(0) == CGRect(x: 0, y: 0, width: 146, height: 293))
            let places = (1...8).map { layout.frame($0).origin }
            #expect(places == [(147, 0), (294, 0), (147, 147), (294, 147), (0, 294), (147, 294), (294, 294), (0, 441)].map { CGPoint(x: $0.0, y: $0.1) })
            for one in 0..<12 { for two in one + 1..<12 { #expect(!layout.frame(one).intersects(layout.frame(two))) } }
        }
    }

    @Test func `высота: и без снимков видно всю камеру`() {
        laid(1) { #expect($0.collectionViewContentSize == CGSize(width: 440, height: 293)) }
        laid(3) { #expect($0.collectionViewContentSize.height == 293) }
        laid(6) { #expect($0.collectionViewContentSize.height == 440) }
        laid(9) { #expect($0.collectionViewContentSize.height == 587) }
    }

    @Test(arguments: [1, 2, 5, 6, 7, 300]) func `на экран попадают все нужные клетки и ничего лишнего`(count: Int) {
        laid(count) { layout in
            for top in stride(from: -200.0, to: 16_000, by: 97) {
                let seen = CGRect(x: 0, y: top, width: 440, height: 600)
                let need = (0..<count).filter { layout.frame($0).intersects(seen) }
                let given = (layout.layoutAttributesForElements(in: seen) ?? []).map(\.indexPath.item)
                #expect(Set(need).isSubset(of: given) && given.count <= need.count + 6 && Set(given).count == given.count, "\(count), \(top)")
            }
        }
    }

    @Test func `длина ролика`() {
        #expect([0.4, 7.2, 59.6, 75, 3600, 3725].map(PhotoCell.clock) == ["0:00", "0:07", "1:00", "1:15", "1:00:00", "1:02:05"])
    }
}

struct SightTests {
    @Test func `кнопки объективов: широкий, телефон и то, что между`() {
        #expect(Sight.zooms(times: 0.5, switches: [2, 8], crops: [4, 16]) == [0.5, 1, 2, 8])      // три объектива, дальний 4× с кадром 8×
        #expect(Sight.zooms(times: 0.5, switches: [2, 10], crops: [4]) == [0.5, 1, 2, 5])
        #expect(Sight.zooms(times: 0.5, switches: [2, 6], crops: []) == [0.5, 1, 3])
        #expect(Sight.zooms(times: 0.5, switches: [2], crops: [4]) == [0.5, 1, 2])                // два объектива
        #expect(Sight.zooms(times: 1, switches: [], crops: [2]) == [1, 2])                        // один
        #expect(Sight.zooms(times: 1, switches: [], crops: []) == [1])                            // передняя
    }
}

struct TiltTests {
    @Test func `линейку ставим мы — молчит, двигает палец — говорит`() throws {
        let dial = TiltDial()
        var turned: [Double] = []
        dial.onTurn = { turned.append($0) }
        dial.frame = CGRect(x: 0, y: 0, width: 440, height: 62)
        dial.layoutIfNeeded()                                                // первая раскладка сама сдвигает линейку к краю
        dial.set(0.1)
        dial.frame.size.width = 375
        dial.layoutIfNeeded()
        #expect(turned.isEmpty)
        dial.set(0)
        let ruler = try #require(dial.subviews.lazy.compactMap { $0 as? UIScrollView }.first)
        ruler.contentOffset.x += 70
        #expect(turned.count == 1 && abs(turned[0] - .pi / 18) < 0.001)      // десять градусов
        ruler.contentOffset.x -= 68                                          // у нуля прилипает
        #expect(turned.last == 0)
    }
}

struct ColorTests {
    @Test func `цвет от страницы`() {
        func parts(_ css: String) -> [Int]? {
            var (red, green, blue, alpha) = (CGFloat(), CGFloat(), CGFloat(), CGFloat())
            guard let color = UIColor(css: css), color.getRed(&red, green: &green, blue: &blue, alpha: &alpha) else { return nil }
            return [red, green, blue, alpha].map { Int(($0 * 255).rounded()) }
        }
        #expect(parts("rgba(36, 35, 40, 0.933)") == [36, 35, 40, 238] && parts("rgb(251, 250, 255)") == [251, 250, 255, 255])
        #expect(parts("rgba(0, 0, 0, 0)") == [0, 0, 0, 0])
        #expect(parts("#242328") == [36, 35, 40, 255])
        for wrong in ["", "transparent", "#24232", "#24232g", "rgb(1, 2)", "rgb(300, 0, 0)", "color(srgb 1 0 0)"] { #expect(parts(wrong) == nil, "\(wrong)") }
    }
}

// MARK: - правка снимка

struct CropTests {
    private let size = CGSize(width: 400, height: 300)

    /// Углы рамки — в точках снимка.
    private func corners(_ crop: Crop, _ box: CGRect) -> [CGPoint] {
        [CGPoint(x: box.minX, y: box.minY), CGPoint(x: box.maxX, y: box.minY), CGPoint(x: box.minX, y: box.maxY), CGPoint(x: box.maxX, y: box.maxY)]
            .map { $0.applying(crop.turn.inverted()) }
    }

    /// Тот же кусок снимка: углы те же, хоть и в другом порядке.
    private func isSame(_ one: Crop, _ two: Crop) -> Bool {
        corners(one, one.box(size)).allSatisfy { corner in corners(two, two.box(size)).contains { hypot($0.x - corner.x, $0.y - corner.y) < 0.01 } }
    }

    @Test(arguments: [0.0, 5, -12, 30, 45, -45], [0, 1, 2, 3]) func `пустоты в рамке не бывает`(degrees: Double, turns: Int) {
        let crop = Crop(turns: turns, isFlipped: turns == 2, tilt: degrees * .pi / 180)
        for box in [CGRect(x: -200, y: -150, width: 400, height: 300), CGRect(x: 150, y: 120, width: 200, height: 100), CGRect(x: -900, y: 10, width: 20, height: 20),
                    CGRect(x: -2000, y: -3000, width: 4000, height: 6000), CGRect(x: -10, y: -140, width: 20, height: 280)] {
            let fit = crop.fit(box, in: size)
            #expect(corners(crop, fit).allSatisfy { abs($0.x) < 200.01 && abs($0.y) < 150.01 }, "\(box)")
            #expect(abs(fit.width / fit.height - box.width / box.height) < 0.001 && fit.width <= box.width + 0.001)
        }
    }

    @Test func `что помещается, стоит где стояло`() {
        let box = CGRect(x: -50, y: -40, width: 80, height: 60)
        for tilt in [0, 0.2] {
            let fit = Crop(tilt: tilt).fit(box, in: size)
            #expect(abs(fit.minX - box.minX) < 0.001 && abs(fit.minY - box.minY) < 0.001 && abs(fit.width - 80) < 0.001 && abs(fit.height - 60) < 0.001)
        }
    }

    @Test func `поворот и зеркало держат тот же кусок снимка`() {
        let start = Crop(tilt: 0.2, frame: CGRect(x: -0.2, y: -0.1, width: 0.3, height: 0.15))
        var crop = start
        for _ in 0..<4 {
            crop.turnLeft()
            #expect(isSame(crop, start))
            crop.mirror()
            #expect(isSame(crop, start))
            crop.mirror()
        }
        #expect(crop.turns == 0 && !crop.isFlipped && abs(crop.tilt - 0.2) < 0.001 && !crop.isPlain)
        crop = Crop()
        crop.turnLeft()
        #expect(crop.box(size) == CGRect(x: -150, y: -200, width: 300, height: 400) && !crop.isPlain)
        crop.mirror()
        #expect(crop.turns == 1 && crop.isFlipped)
    }
}

struct DevelopTests {
    /// Четверти: красная, зелёная, синяя, белая.
    private func picture(_ width: Int = 80, _ height: Int = 40) -> CGImage {
        let form = UIGraphicsImageRendererFormat()
        (form.scale, form.opaque, form.preferredRange) = (1, true, .standard)
        return UIGraphicsImageRenderer(size: CGSize(width: width, height: height), format: form).image { page in
            for (at, color) in [UIColor.red, .green, .blue, .white].enumerated() {
                color.setFill()
                page.fill(CGRect(x: at % 2 * width / 2, y: at / 2 * height / 2, width: width / 2, height: height / 2))
            }
        }.cgImage!
    }

    private func flat(_ gray: Double) -> CGImage {
        let form = UIGraphicsImageRendererFormat()
        (form.scale, form.opaque, form.preferredRange) = (1, true, .standard)
        return UIGraphicsImageRenderer(size: CGSize(width: 90, height: 60), format: form).image { page in
            UIColor(red: gray, green: gray * 0.8, blue: gray * 0.6, alpha: 1).setFill()
            page.fill(CGRect(x: 0, y: 0, width: 90, height: 60))
        }.cgImage!
    }

    /// Красный, зелёный, синий в этой доле картинки.
    private func dot(_ image: CGImage, _ x: Double, _ y: Double) -> [Double] {
        var bytes = [UInt8](repeating: 0, count: image.width * image.height * 4)
        let page = CGContext(data: &bytes, width: image.width, height: image.height, bitsPerComponent: 8, bytesPerRow: image.width * 4,
                             space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue)!
        page.draw(image, in: CGRect(x: 0, y: 0, width: image.width, height: image.height))
        let at = (Int(y * Double(image.height)) * image.width + Int(x * Double(image.width))) * 4
        return bytes[at..<at + 3].map { Double($0) }
    }

    /// Цвета четвертей: слева направо, сверху вниз.
    private func quarters(_ image: CGImage?) -> String {
        guard let image else { return "нет" }
        return [(0.25, 0.25), (0.75, 0.25), (0.25, 0.75), (0.75, 0.75)].map { x, y in
            switch dot(image, x, y).map({ $0 > 128 }) {
            case [true, false, false]: "К"
            case [false, true, false]: "З"
            case [false, false, true]: "С"
            case [true, true, true]: "Б"
            case [false, false, false]: "Ч"
            default: "?"
            }
        }.joined()
    }

    private func render(_ crop: Crop = Crop(), ink: Data? = nil, side: Double = 1000) -> CGImage? {
        Develop.render(picture(), Edit(crop: crop, ink: ink), side: side)
    }

    @Test func `поворот, зеркало и рамка — так, как видно на экране`() {
        #expect(quarters(render()) == "КЗСБ")
        #expect(quarters(render(Crop(turns: 1))) == "СКБЗ" && quarters(render(Crop(turns: 2))) == "БСЗК" && quarters(render(Crop(turns: 3))) == "ЗБКС")
        #expect(quarters(render(Crop(isFlipped: true))) == "ЗКБС")
        var crop = Crop()
        crop.turnLeft()
        #expect(quarters(render(crop)) == "ЗБКС" && render(crop)?.width == 40 && render(crop)?.height == 80)
        crop.mirror()
        #expect(quarters(render(crop)) == "БЗСК")
        let right = render(Crop(frame: CGRect(x: 0, y: -0.25, width: 0.5, height: 0.5)))
        #expect(quarters(right) == "ЗЗББ" && right?.width == 40 && right?.height == 40)
    }

    @Test func `размер — по длинной стороне, больше снимка не делаем`() {
        #expect(render(side: 40)?.width == 40 && render(side: 40)?.height == 20 && render(side: 5000)?.width == 80)
        #expect(quarters(render(Crop(turns: 1), side: 40)) == "СКБЗ" && render(Crop(turns: 1), side: 40)?.height == 40)
        #expect(render(Crop(frame: .zero)) == nil)
    }

    @Test func `рисунок поворачивается вместе со снимком, а чёрное остаётся чёрным`() {
        let points = stride(from: 180.0, through: 320, by: 20).map {
            PKStrokePoint(location: CGPoint(x: $0, y: 125), timeOffset: 0, size: CGSize(width: 150, height: 150), opacity: 1, force: 1, azimuth: 0, altitude: .pi / 2)
        }
        let ink = PKDrawing(strokes: [PKStroke(ink: PKInk(.monoline, color: .black), path: PKStrokePath(controlPoints: points, creationDate: .now))]).dataRepresentation()
        #expect(quarters(render(ink: ink)) == "ЧЗСБ" && quarters(render(Crop(turns: 1), ink: ink)) == "СЧБЗ")
        #expect(quarters(render(Crop(isFlipped: true), ink: ink)) == "ЗЧБС")
    }

    @Test func `ползунки`() throws {
        func turned(_ dial: Tune.Dial, _ value: Double, _ gray: Double = 0.5) throws -> CGImage {
            var tune = Tune()
            tune[dial] = value
            return try #require(Develop.render(flat(gray), Edit(tune: tune), side: 1000))
        }
        func light(_ image: CGImage, _ x: Double = 0.5, _ y: Double = 0.5) -> Double { dot(image, x, y).reduce(0, +) / 3 }
        let plain = light(flat(0.5)), dark = light(flat(0.15)), bright = light(flat(0.85))
        #expect(try light(turned(.light, 1)) > plain + 20 && light(turned(.light, -1)) < plain - 20)
        #expect(try light(turned(.contrast, 1, 0.15)) < dark - 5 && light(turned(.contrast, -1, 0.15)) > dark + 5)
        #expect(try light(turned(.shadows, 1, 0.15)) > dark + 5 && light(turned(.highlights, -1, 0.85)) < bright - 5 && light(turned(.highlights, 1, 0.6)) > light(flat(0.6)) + 3)
        #expect(try light(turned(.vignette, 1), 0.02, 0.04) < light(turned(.vignette, 1)) - 10)
        let warm = try dot(turned(.warmth, 1), 0.5, 0.5), cold = try dot(turned(.warmth, -1), 0.5, 0.5), usual = dot(flat(0.5), 0.5, 0.5)
        #expect(warm[0] - warm[2] > usual[0] - usual[2] + 10 && cold[0] - cold[2] < usual[0] - usual[2] - 10)
        let grey = try dot(turned(.color, -1), 0.5, 0.5), rich = try dot(turned(.color, 1), 0.5, 0.5)
        #expect(grey.max()! - grey.min()! < 4 && rich.max()! - rich.min()! > usual.max()! - usual.min()! + 10)
        for dial in Tune.Dial.allCases { #expect(try turned(dial, 1).width == 90 && turned(dial, 1).height == 60) }
    }

    @Test func `ползунок не уходит за край, а у резкости и виньетки нет минуса`() {
        var tune = Tune()
        #expect(tune.isPlain && Tune.Dial.allCases.count == 8)
        for dial in Tune.Dial.allCases {
            tune[dial] = -7
            #expect(tune[dial] == (dial == .sharp || dial == .vignette ? 0 : -1))
            tune[dial] = 7
            #expect(tune[dial] == 1 && !tune.isPlain)
            tune[dial] = 0
        }
        #expect(tune.isPlain)
    }

    /// Снимок на диске; `turned` — лежит на боку и помечен, как его повернуть.
    private func photo(_ name: String, _ width: Int, _ height: Int, turned: Bool = false) throws -> URL {
        let place = Documents.place(name)
        let sheet = try #require(CGImageDestinationCreateWithURL(place as CFURL, UTType.jpeg.identifier as CFString, 1, nil))
        CGImageDestinationAddImage(sheet, picture(width, height), [kCGImagePropertyOrientation: turned ? 6 : 1] as CFDictionary)
        #expect(CGImageDestinationFinalize(sheet))
        return place
    }

    @Test func `файл: размер, имя, прежнего больше нет`() async throws {
        let source = try photo("IMG_1.HEIC", 3200, 1600)
        let ready = try #require(await Develop.file(source, Edit(crop: Crop(turns: 1))))
        let image = try #require(Develop.load(ready, side: 9000))
        #expect(ready.lastPathComponent == "IMG_1.jpg" && image.height == 2560 && image.width == 1280 && quarters(image) == "СКБЗ")
        #expect(!FileManager.default.fileExists(atPath: source.path(percentEncoded: false)))
        let large = try #require(await Develop.file(try photo("IMG_2.jpg", 3200, 1600), Edit(isHD: true)))
        #expect(large.lastPathComponent == "IMG_2.jpg" && Develop.load(large, side: 9000)?.width == 3200)
    }

    @Test func `снимок, снятый на боку, встаёт прямо и правится стоя`() async throws {
        let file = try photo("IMG_3.jpg", 80, 40, turned: true)
        #expect(quarters(Develop.load(file, side: 1000)) == "СКБЗ")
        let ready = try #require(await Develop.file(file, Edit(crop: Crop(turns: 3))))
        #expect(quarters(Develop.load(ready, side: 1000)) == "КЗСБ")         // лёг обратно
    }
}

// MARK: - выбор

struct CropViewTests {
    private let view: CropView, pan = TestPan(), touch = TestTouch()

    init() {
        let form = UIGraphicsImageRendererFormat()
        form.scale = 1
        let page = UIGraphicsImageRenderer(size: CGSize(width: 400, height: 300), format: form).image { _ in }
        view = CropView(page.cgImage!, Edit(), .zero)
        view.frame = CGRect(x: 0, y: 0, width: 440, height: 956)
        view.layoutIfNeeded()
    }

    /// Палец лёг на `down`, узнали его на `seen`, увёл он на `shift`.
    private func drag(_ down: CGPoint, seen: CGPoint, _ shift: CGPoint) {
        touch.place = down
        #expect(view.gestureRecognizer(pan, shouldReceive: touch))
        (pan.now, pan.place, pan.shift) = (.began, seen, .zero)
        view.panned(pan)
        (pan.now, pan.shift) = (.changed, shift)
        view.panned(pan)
        pan.now = .ended
        view.panned(pan)
    }

    @Test func `рванули за угол рамки — идёт угол, снимок стоит`() throws {
        let spot = view.goal, whole = Crop().box(CGSize(width: 1, height: 0.75))
        drag(CGPoint(x: spot.maxX - 4, y: spot.maxY - 4), seen: CGPoint(x: spot.maxX - 70, y: spot.maxY - 70), CGPoint(x: -spot.width / 4, y: -spot.height / 4))
        let box = try #require(view.result().crop.frame)
        #expect(abs(box.width - whole.width * 0.75) < 0.001 && abs(box.height - whole.height * 0.75) < 0.001)
        #expect(abs(box.minX - whole.minX) < 0.001 && abs(box.minY - whole.minY) < 0.001)
    }

    @Test func `взялись за середину — рамка прежняя`() {
        let spot = view.goal
        drag(CGPoint(x: spot.midX, y: spot.midY), seen: CGPoint(x: spot.maxX - 4, y: spot.maxY - 4), CGPoint(x: -60, y: -40))
        #expect(view.result().crop.frame == nil)
    }
}

struct BasketTests {
    private func shot(_ name: String) throws -> Item {
        let place = Documents.place(name + ".jpg"), form = UIGraphicsImageRendererFormat()
        form.scale = 1
        try UIGraphicsImageRenderer(size: CGSize(width: 80, height: 40), format: form).image { $0.fill(CGRect(x: 0, y: 0, width: 80, height: 40)) }
            .jpegData(compressionQuality: 0.8)?.write(to: place)
        return Item(shot: place, isFilm: false)
    }

    private func isThere(_ file: URL?) -> Bool { file.map { FileManager.default.fileExists(atPath: $0.path(percentEncoded: false)) } ?? false }

    @Test func `номера по порядку, десять — предел`() throws {
        let basket = Basket(), items = try (0..<11).map { try shot("\($0)") }
        for item in items.prefix(10) { #expect(!basket.isFull && basket.toggle(item)) }
        #expect(basket.isFull && !basket.toggle(items[10]) && basket.order(items[10].id) == 0)
        #expect(basket.order(items[0].id) == 1 && basket.order(items[9].id) == 10)
        #expect(basket.toggle(items[2]) && basket.order(items[2].id) == 0 && basket.order(items[3].id) == 3 && basket.items.count == 9)
        #expect(basket.toggle(items[10]) && basket.order(items[10].id) == 10)
    }

    @Test func `готовый файл — копия: снятое остаётся, а раздумали — копии нет`() async throws {
        let item = try shot("снято")
        let ready = await item.file(), again = await item.file()
        #expect(isThere(ready) && ready == again && ready?.path() != item.id)
        item.forget()
        for _ in 0..<200 where isThere(ready) { try await Task.sleep(for: .milliseconds(5)) }
        #expect(!isThere(ready) && isThere(URL(fileURLWithPath: item.id)))
        #expect(isThere(await item.file()))                                  // выбрали снова
    }

    @Test func `поправили — файл новый, с правкой; вернули как было — без неё`() async throws {
        let item = try shot("правка")
        let before = await item.file()
        item.change(Edit(crop: Crop(turns: 1)), look: UIImage())
        let after = try #require(await item.file())
        #expect(after != before && item.look != nil && Develop.load(after, side: 1000)?.height == 80)
        item.change(Edit(), look: UIImage())
        let plain = try #require(await item.file())
        #expect(item.look == nil && Develop.load(plain, side: 1000)?.height == 40)
    }

    @Test func `файла нет — ответ «нет», и потом можно попробовать снова`() async throws {
        let place = Documents.place("пропал.jpg"), item = Item(shot: place, isFilm: false)
        #expect(await item.file() == nil)
        try Data(contentsOf: URL(fileURLWithPath: try shot("на месте").id)).write(to: place)
        #expect(isThere(await item.file()))
    }
}

// MARK: - скрепка на странице

/// О чём страница и приложение договариваются, когда нажата скрепка.
struct ClipTests {
    private let screen: PageScreen, window: UIWindow, gallery = Hand()

    init() throws {
        window = UIWindow(windowScene: try #require(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first))
        window.frame = CGRect(x: 0, y: 0, width: 440, height: 956)
        screen = PageScreen(role: TelegramRole(cloud: freshMemory()), haptics: Quiet(), store: .nonPersistent(), calls: NoCalls(),
                            outside: { _ in }, paste: { nil }, offer: { _, _ in }, gallery: gallery, studio: .stand)
        window.rootViewController = screen
        window.isHidden = false
        screen.warm(origin: URL(string: "http://127.0.0.1:8903/")!, telegram: false)
        window.layoutIfNeeded()
        screen.bridge?.receive(from: "page", "boot", [:])
    }

    private func say(_ type: String, _ words: JSON) { screen.bridge?.receive(from: "page", type, words) }
    private var told: [JSON] { screen.bridge?.backlog.items.filter { $0.type == "attach" }.map(\.data) ?? [] }

    private func press(y: Double = 862, _ text: String = "") {
        say("attach", ["op": "open", "rect": ["x": 12, "y": .number(y), "w": 46, "h": 46], "text": .string(text),
                       "fill": "rgba(36, 35, 40, 0.933)", "ink": "rgb(251, 250, 255)"])
    }

    private func keyboard(_ height: Double) {
        let whole = screen.view.convert(screen.view.bounds, to: nil)
        let end = CGRect(x: 0, y: whole.maxY - height, width: whole.width, height: max(height, 1))
        NotificationCenter.default.post(name: UIResponder.keyboardWillChangeFrameNotification, object: window.screen, userInfo: [
            UIResponder.keyboardFrameEndUserInfoKey: NSValue(cgRect: window.convert(end, to: window.screen.coordinateSpace)),
            UIResponder.keyboardAnimationDurationUserInfoKey: 0.0, UIResponder.keyboardAnimationCurveUserInfoKey: UInt(7),
        ])
    }

    @Test func `шторке — подпись, место и цвета скрепки`() throws {
        screen.isInCall = { true }
        press("подпись")
        screen.pick(many: true) { _ in }
        let clip = try #require(gallery.clip)
        #expect(clip.text == "подпись" && clip.isCameraBusy && gallery.opened == 0)
        #expect(clip.spot() == screen.view.convert(CGRect(x: 12, y: 862, width: 46, height: 46), to: nil))
        #expect(clip.fill == UIColor(css: "rgba(36, 35, 40, 0.933)") && clip.ink == UIColor(css: "rgb(251, 250, 255)") && clip.rides().isEmpty)
        say("attach", ["op": "place", "rect": ["x": 12, "y": 700, "w": 46, "h": 46]])
        #expect(clip.spot()?.minY == screen.view.convert(CGPoint(x: 0, y: 700), to: nil).y)
        say("attach", ["op": "place", "rect": ["x": 12, "y": 3000, "w": 46, "h": 46]])
        #expect(clip.spot() == nil)                                          // уехала с экрана: возвращаться некуда
        say("attach", ["op": "place"])
        #expect(clip.spot() == nil)
    }

    @Test func `обычная просьба о фото — обычная медиатека`() {
        say("pick", ["kind": "photos"])
        screen.pick(many: false) { _ in }
        #expect(gallery.clip == nil && gallery.opened == 1)
    }

    @Test func `пока шторка не поднялась, место скрепки держит снимок, а из-под клавиатуры — сама страница`() throws {
        say("kb", ["own": true])
        var before = screen.view.subviews.count
        press()
        #expect(screen.view.subviews.count == before + 1)
        screen.pick(many: true) { _ in }
        gallery.clip?.show(false) {}
        #expect(screen.view.subviews.count == before)
        gallery.done?(nil, "")
        keyboard(300)
        before = screen.view.subviews.count
        press(y: 562)
        #expect(screen.view.subviews.count == before)
    }

    @Test func `нажали при клавиатуре — скрепка встанет ниже, чем стоит`() throws {
        say("kb", ["own": true])
        keyboard(300)
        press(y: 562)
        screen.pick(many: true) { _ in }
        let clip = try #require(gallery.clip), here = screen.view.convert(CGPoint(x: 0, y: 562), to: nil).y
        #expect(clip.spot()?.minY == here)
        keyboard(0)
        #expect(clip.spot()?.minY == here + 300 - screen.view.safeAreaInsets.bottom)
    }

    @Test func `клавиатура шторки чат под ней не двигает`() {
        say("kb", ["own": true])
        press()
        screen.pick(many: true) { _ in }
        let words = screen.bridge?.backlog.items.count
        keyboard(300)
        #expect(screen.bridge?.backlog.items.count == words)
        gallery.done?(nil, "")
        keyboard(300)
        #expect(screen.bridge?.backlog.items.last?.type == "kb")
    }

    @Test func `странице — подпись и отправлено ли, до самих файлов`() {
        var given: [URL]?, wordsBefore = 0
        press()
        screen.pick(many: true) { given = $0; wordsBefore = told.count }
        gallery.done?([URL(fileURLWithPath: "/a.jpg")], "с подписью")
        #expect(given?.count == 1 && told.last == ["text": "с подписью", "sent": true] && wordsBefore == told.count)
        press()
        screen.pick(many: true) { given = $0 }
        gallery.done?(nil, "не отправил")
        #expect(given == nil && told.last == ["text": "не отправил", "sent": false])
    }

    @Test func `скрепку прячет, когда шторку уже видно, а показывает — и ждёт, пока та нарисована`() async throws {
        press()
        screen.pick(many: true) { _ in }
        let clip = try #require(gallery.clip)
        clip.show(false) {}
        #expect(told.isEmpty)                                                // этот кадр ещё не ушёл
        try await until { told.last == ["on": true] }
        var isDrawn = false
        clip.show(true) { isDrawn = true }
        #expect(told.last == ["on": false] && !isDrawn)
        try await until { isDrawn }
    }

    @Test func `просьбы о файлах не пришло — скрепку странице возвращаем`() async throws {
        press()
        try await until { told.last == ["on": false] }
        #expect(gallery.clip == nil)
        screen.pick(many: true) { _ in }
        #expect(gallery.clip == nil && gallery.opened == 1)                  // следующая просьба — уже не скрепка
    }

    @Test func `где встала скрепка, спрашиваем, только пока шторка открыта`() async throws {
        press()
        screen.pick(many: true) { _ in }
        try await until { told.last == ["ask": true] }
        gallery.done?(nil, "")
        let count = told.count
        try await Task.sleep(for: .seconds(0.7))
        #expect(told.count == count)
    }

    @Test func `чат сменился или начался звонок — шторку закрыть`() {
        gallery.closed = 0
        screen.putAway()
        #expect(gallery.closed == 0)                                         // её и не открывали
        press()
        screen.pick(many: true) { _ in }
        say("attach", ["op": "close"])
        #expect(gallery.closed == 1)
        screen.putAway()
        #expect(gallery.closed == 2)
    }

    // MARK: записанное — той же дорогой

    /// Отправленная запись уже готова и ждёт страницу.
    private func letter() async throws -> (id: Int, mail: Mail) {
        let mail = try #require(screen.recorder?.mail), id = mail.next(), place = Documents.place("Голосовое.m4a")
        try Data([1]).write(to: place)
        mail.send(id) { place }
        try await until { mail.file(id) != nil }
        return (id, mail)
    }

    @Test func `страница назвала номер — ей файл с этим номером, и медиатека ни при чём`() async throws {
        let (id, mail) = try await letter()
        var given: [URL]?
        say("record", ["op": "pick", "id": .number(Double(id))])
        screen.pick(many: false) { given = $0 }
        #expect(given == [try #require(mail.file(id))] && gallery.opened == 0 && gallery.clip == nil)
        say("record", ["op": "took", "id": .number(Double(id))])
        #expect(mail.isEmpty)
        given = []
        say("record", ["op": "pick", "id": .number(Double(id))])
        screen.pick(many: false) { given = $0 }
        #expect(given == nil && gallery.opened == 0)                         // уже забрала — второго нет, но и чужого не предлагаем
        _ = try await letter()
        screen.bridge?.receive(from: "page", "boot", [:])
        #expect(mail.isEmpty)                                                // началась заново — о прежних сообщениях не знает
    }

    @Test func `запись знает, сколько сверху занято вырезом`() {
        screen.additionalSafeAreaInsets.top = 40
        window.layoutIfNeeded()
        let spot: JSON = ["x": 12, "y": 862, "w": 46, "h": 46], top = screen.view.safeAreaInsets.top
        say("record", ["op": "start", "video": true, "key": spot, "field": spot, "clip": spot])
        #expect(top >= 40 && screen.recorder?.stage?.seat.top == top)
        say("record", ["op": "drop"])
    }

    @Test func `просьба о записи осталась без ответа, а человек нажал скрепку — ему шторка, а не запись`() async throws {
        let (id, mail) = try await letter()
        say("record", ["op": "pick", "id": .number(Double(id))])
        press()
        screen.pick(many: true) { _ in }
        #expect(gallery.clip != nil && mail.file(id) != nil)
        say("record", ["op": "pick", "id": .number(Double(id))])
        gallery.done?(nil, "")
        press()
        gallery.clip = nil
        screen.pick(many: true) { _ in }
        #expect(gallery.clip != nil)
        gallery.done?(nil, "")
        var given: [URL]?
        say("record", ["op": "pick", "id": .number(Double(id))])
        screen.pick(many: false) { given = $0 }
        #expect(given?.first?.lastPathComponent == "\(id).m4a")              // закрыли шторку — дошла и запись
    }

    @Test func `странице говорим, что шторка есть`() { #expect(Bridge.script(telegram: false).contains("'attach'")) }

    private func until(_ isTrue: () -> Bool) async throws {
        for _ in 0..<300 where !isTrue() {
            try await Task.sleep(for: .milliseconds(10))
            CFRunLoopWakeUp(CFRunLoopGetMain())
        }
        #expect(isTrue())
    }

    private final class Hand: Gallery {
        var clip: Clip?, done: (([URL]?, String) -> Void)?, opened = 0, closed = 0
        func open(many: Bool, over screen: UIViewController, _ done: @escaping ([URL]?) -> Void) { opened += 1; done(nil) }
        func attach(_ clip: Clip, over screen: UIViewController, _ done: @escaping ([URL]?, String) -> Void) { (self.clip, self.done) = (clip, done) }
        func warm() {}
        func close() { closed += 1 }
    }
}

// MARK: - сама шторка

struct AttachScreenTests {
    private let window: UIWindow, root = UIViewController(), lens = Blind()

    init() throws {
        window = UIWindow(windowScene: try #require(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first))
        window.frame = CGRect(x: 0, y: 0, width: 440, height: 956)
        window.rootViewController = root
        window.isHidden = false
    }

    /// Настоящую медиатеку мака не трогаем: она задала бы вопрос на его экране.
    private final class Door {
        var access: Shelf.Access, answer: Shelf.Access, asked = 0, watched = 0
        init(_ access: Shelf.Access, answer: Shelf.Access) { (self.access, self.answer) = (access, answer) }
        var shelf: Shelf {
            var source = Shelf.Source()
            source.access = { self.access }
            source.ask = { self.asked += 1; self.access = self.answer }
            source.recents = { .empty }
            source.watch = { _, isOn in self.watched += isOn ? 1 : -1 }
            return Shelf(source)
        }
    }

    private func rise(_ door: Door, _ clip: Clip = Clip(), lens: (any Lens)? = nil) -> AttachScreen {
        let sheet = AttachScreen(clip, lens: lens, shelf: door.shelf)
        root.present(sheet, animated: false)
        window.layoutIfNeeded()
        return sheet
    }

    private func until(_ isTrue: () -> Bool) async throws {
        for _ in 0..<300 where !isTrue() {
            try await Task.sleep(for: .milliseconds(10))
            CFRunLoopWakeUp(CFRunLoopGetMain())
        }
        #expect(isTrue())
    }

    @Test func `не пустили при первом же вопросе — вместо фото две кнопки`() async throws {
        let door = Door(.unknown, answer: .none), sheet = rise(door)
        let blank = try #require(sheet.view.first(BlankShelf.self)), head = try #require(sheet.view.first(AttachTop.self))
        #expect(blank.isHidden)
        try await until { !blank.isHidden }
        #expect(door.asked == 1 && head.more.isHidden && !head.title.isEnabled && door.watched == 0)
        #expect(blank.subviews.compactMap { ($0 as? UIButton)?.configuration?.title } == ["Открыть доступ", "Выбрать фото"])
        sheet.close()
    }

    @Test func `пустили к части и ничего не открыли — есть «плюс»`() async throws {
        let door = Door(.unknown, answer: .some), sheet = rise(door)
        let blank = try #require(sheet.view.first(BlankShelf.self)), head = try #require(sheet.view.first(AttachTop.self))
        #expect(head.more.isHidden)
        try await until { !head.more.isHidden }
        #expect(blank.isHidden && head.title.isEnabled && door.watched == 1)
    }

    @Test func `не пустили раньше — второй раз не спрашиваем`() throws {
        let door = Door(.none, answer: .full), sheet = rise(door)
        #expect(door.asked == 0 && sheet.view.first(BlankShelf.self)?.isHidden == false)
        sheet.close()
    }

    @Test func `закрыли — набранное возвращается, ответ ровно один, камера выключена, экрана нет`() async throws {
        var clip = Clip(text: "начал писать"), shown: [Bool] = [], answers: [String] = []
        clip.spot = { CGRect(x: 12, y: 862, width: 46, height: 46) }
        clip.show = { isOn, then in shown.append(isOn); then() }
        let sheet = rise(Door(.none, answer: .none), clip, lens: lens)
        sheet.onDone = { files, words in answers.append((files == nil ? "нет " : "файлы ") + words) }
        try await until { shown == [false] && lens.log == ["включили"] }
        sheet.close()
        sheet.close()
        #expect(answers == ["нет начал писать"] && lens.log == ["включили", "выключили"])
        try await until { root.presentedViewController == nil }
        #expect(shown == [false, true])
    }

    @Test func `скрепки на экране уже нет — уезжает вниз и тоже закрывается`() async throws {
        let sheet = rise(Door(.none, answer: .none))
        sheet.close()
        try await until { root.presentedViewController == nil }
    }

    @Test func `скрепка ещё едет за клавиатурой — шторка растёт с неё же`() async throws {
        var clip = Clip()
        let ride = CABasicAnimation(keyPath: "position.y")
        (ride.fromValue, ride.toValue, ride.isAdditive, ride.duration) = (-300, 0, true, 60)
        clip.spot = { CGRect(x: 12, y: 862, width: 46, height: 46) }
        clip.rides = { [ride] }
        let sheet = rise(Door(.none, answer: .none), clip), card = try #require(sheet.grid.superview?.superview?.superview)
        try await until { card.layer.animation(forKey: "ride0") != nil }
        let extra = try #require(card.layer.animation(forKey: "ride0") as? CABasicAnimation)
        #expect(extra.isAdditive && extra.fromValue as? Double == -300)
        #expect((card.layer.animation(forKey: "y") as? CABasicAnimation)?.fromValue as? Double == 885)
        sheet.close()
    }

    private final class Blind: Lens {
        let view = UIView()
        var sight: Sight?, log: [String] = []
        var onSight: (Sight?) -> Void = { _ in }, onLast: (UIImage) -> Void = { _ in }
        func start() { log.append("включили") }
        func stop() { log.append("выключили") }
        func flip() {}
        func zoom(_ times: Double, smooth: Bool) {}
        func focus(_ point: CGPoint) {}
        func shoot(flash: Bool) async -> URL? { nil }
        func film(_ isOn: Bool) {}
        func record(light: Bool, _ done: @escaping (URL?) -> Void) { done(nil) }
        func stopRecording() {}
    }
}

private extension UIView {
    /// Первый такой вид внутри.
    func first<Kind: UIView>(_ kind: Kind.Type) -> Kind? { self as? Kind ?? subviews.lazy.compactMap { $0.first(kind) }.first }
}

private final class Quiet: Haptics {
    func warm() {}
    func play(_ feel: Feel, _ strength: Double) {}
    func allowWhileRecording() {}
}
