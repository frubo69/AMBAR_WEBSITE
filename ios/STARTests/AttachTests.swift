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

    @Test func `снимок файлом уходит как есть, картинкой — уменьшенным`() async throws {
        // Шум: такой снимок тяжёлый, и его есть куда уменьшать.
        let (wide, high) = (3000, 2000), place = Documents.place("большой.jpg")
        let pen = try #require(CGContext(data: nil, width: wide, height: high, bitsPerComponent: 8, bytesPerRow: wide, space: CGColorSpaceCreateDeviceGray(), bitmapInfo: 0))
        arc4random_buf(pen.data, wide * high)
        try UIImage(cgImage: #require(pen.makeImage())).jpegData(compressionQuality: 0.95)?.write(to: place)
        let whole = try Data(contentsOf: place)
        let paper = try #require(await Item(shot: place, isFilm: false, isPaper: true).file()), photo = try #require(await Item(shot: place, isFilm: false).file())
        #expect(try Data(contentsOf: paper) == whole)
        #expect(try Data(contentsOf: photo) != whole)
    }

    @Test func `файла нет — ответ «нет», и потом можно попробовать снова`() async throws {
        let place = Documents.place("пропал.jpg"), item = Item(shot: place, isFilm: false)
        #expect(await item.file() == nil)
        try Data(contentsOf: URL(fileURLWithPath: try shot("на месте").id)).write(to: place)
        #expect(isThere(await item.file()))
    }
}

// MARK: - файлы в шторке

private func paper(_ id: String, _ name: String, _ size: Int = 2048) throws -> Paper {
    try #require(Paper(["id": .string(id), "name": .string(name), "size": .number(Double(size)), "ts": 1_798_847_400_000]))
}

struct PaperTests {
    @Test(arguments: [(0, "0 Б"), (260, "260 Б"), (1023, "1023 Б"), (1024, "1 КБ"), (1025, "2 КБ"), (1_048_576, "1.0 МБ"), (2_621_440, "2.5 МБ")])
    func `вес — как у сообщения в чате`(_ size: Int, _ words: String) { #expect(Paper.weight(size) == words) }

    @Test(arguments: [("Счёт.PDF", "pdf"), ("архив.tar.gz", "gz"), ("без вида", ""), ("текст.markdown", "")])
    func `на значке — вид файла, длинный не пишем`(_ name: String, _ kind: String) throws { #expect(try paper("1", name).kind == kind) }

    @Test func `под именем — вес и когда послан`() throws {
        let file = try paper("1", "а.pdf", 95_000), day = Paper.clock.string(from: file.time)
        #expect(file.time == Date(timeIntervalSince1970: 1_798_847_400) && file.about == "93 КБ • " + day && day.contains(" янв. 2027 в "))
    }

    @Test func `страница прислала список — он по порядку, а без имени или номера файла нет`() {
        let papers = Papers()
        var times = 0
        papers.onChange = { times += 1 }
        papers.take(["files": [["id": "2", "name": "б.txt", "size": 1, "ts": 2], ["id": "1", "name": "а.txt"], ["id": "3"], ["name": "в.txt"]],
                     "audio": [["id": "9", "name": "песня.mp3"]]])
        #expect(papers.sent.map(\.id) == ["2", "1"] && papers.music.map(\.name) == ["песня.mp3"] && times == 1)
        papers.take([:])
        #expect(papers.sent.isEmpty && papers.music.isEmpty && times == 2)
    }

    @Test func `значок рисуется один раз, цвет — по виду файла`() throws {
        func paint(_ kind: String) throws -> Data {
            let dot = CGRect(x: 2, y: 20, width: 1, height: 1), look = UIGraphicsImageRendererFormat()
            look.scale = 1
            return try #require(UIGraphicsImageRenderer(size: dot.size, format: look).image { _ in PaperIcon.image(kind).draw(at: CGPoint(x: -dot.minX, y: -dot.minY)) }.pngData())
        }
        #expect(PaperIcon.image("pdf") === PaperIcon.image("pdf") && PaperIcon.image("pdf").size == CGSize(width: 40, height: 40))
        #expect(try paint("pdf") == paint("pptx"))
        #expect(try Set([paint("pdf"), paint("xlsx"), paint("zip"), paint("txt")]).count == 4)
    }
}

struct ScanTests {
    private func sheet(_ width: Double, _ height: Double) -> UIImage {
        let look = UIGraphicsImageRendererFormat()
        (look.scale, look.opaque) = (1, true)
        return UIGraphicsImageRenderer(size: CGSize(width: width, height: height), format: look).image { pen in
            UIColor.white.setFill()
            pen.fill(CGRect(x: 0, y: 0, width: width, height: height))
            UIColor.black.setFill()
            pen.fill(CGRect(x: width * 0.2, y: height * 0.2, width: width * 0.6, height: 20))
        }
    }

    @Test func `листы — в один PDF: ширина как у А4, высота по снимку`() async throws {
        let place = Documents.place("листы.pdf"), file = try #require(await Scan.bind([sheet(1200, 1600), sheet(4000, 2000)], place))
        let book = try #require(CGPDFDocument(file as CFURL))
        #expect(file == place && book.numberOfPages == 2)
        #expect(book.page(at: 1)?.getBoxRect(.mediaBox).size == CGSize(width: 595, height: 793))
        #expect(book.page(at: 2)?.getBoxRect(.mediaBox).size == CGSize(width: 595, height: 298))
        #expect(Slim.weight(file) < 600_000)
    }

    @Test func `листов нет — и файла нет`() async {
        let place = Documents.place("пусто.pdf")
        #expect(await Scan.bind([], place) == nil)
        #expect(await Scan.bind([UIImage()], place) == nil)
        #expect(!FileManager.default.fileExists(atPath: place.path(percentEncoded: false)))
    }

    @Test func `имя — по дню и часу, годное для файла`() {
        let name = Scan.name(Date(timeIntervalSince1970: 1_798_847_400))
        #expect(name.hasPrefix("Скан ") && name.hasSuffix(".pdf") && name.contains("2027") && !name.contains { "/:".contains($0) })
    }
}

struct PaperPageTests {
    private let page = PaperPage("Файл", [.photos, .files], header: "Недавно отправленные"), window: UIWindow

    init() throws {
        window = UIWindow(windowScene: try #require(UIApplication.shared.connectedScenes.compactMap { $0 as? UIWindowScene }.first))
        window.frame = CGRect(x: 0, y: 0, width: 430, height: 900)
        window.isHidden = false
        page.frame = window.bounds
        window.addSubview(page)
        window.layoutIfNeeded()
    }

    private func papers(_ count: Int) throws -> [Paper] { try (1...count).map { try paper("\($0)", "файл \($0).pdf") } }
    private var rows: Int { page.list.numberOfRows(inSection: 0) }
    private func at(_ row: Int) -> IndexPath { IndexPath(row: row, section: 0) }

    @Test func `пока списка нет — только откуда взять новый, потом — и посланное`() throws {
        #expect(rows == 2)
        page.show(try papers(3))
        #expect(rows == 6 && (0..<6).map { page.tableView(page.list, heightForRowAt: at($0)) } == [54, 54, 58.5, 64.5, 64.5, 64.5])
        page.list.layoutIfNeeded()
        let high: CACornerMask = [.layerMinXMinYCorner, .layerMaxXMinYCorner], low: CACornerMask = [.layerMinXMaxYCorner, .layerMaxXMaxYCorner]
        let corners = [0, 1, 3, 4, 5].map { (page.list.cellForRow(at: at($0)) as? PlateRow)?.plate.layer.maskedCorners }
        #expect(corners == [high, low, high, [], low])
        page.show([try paper("1", "один.pdf")])
        page.list.layoutIfNeeded()
        #expect((page.list.cellForRow(at: at(3)) as? PlateRow)?.plate.layer.maskedCorners == high.union(low))
    }

    @Test func `первая группа стоит там же, где у телеграма`() {
        #expect(page.list.contentOffset.y == -68 && page.list.rectForRow(at: at(0)).minY - page.list.contentOffset.y == 92)
    }

    @Test func `нажали — ушёл, а пока отмечают — отметка`() throws {
        var sent: [String] = [], ways: [PaperPage.Way] = [], counts: [Int?] = []
        page.onSend = { sent.append($0.id) }
        page.onWay = { ways.append($0) }
        page.onMark = { counts.append($0) }
        page.show(try papers(4))
        for row in [1, 2, 4] { page.tableView(page.list, didSelectRowAt: at(row)) }
        #expect(ways == [.files] && sent == ["2"] && counts.isEmpty)
        page.toggle(try papers(4)[0])
        page.tableView(page.list, didSelectRowAt: at(5))
        #expect(page.marked == ["1", "3"] && counts == [1, 2] && sent == ["2"])
        page.tableView(page.list, didSelectRowAt: at(3))
        #expect(page.marked == ["3"] && counts == [1, 2, 1])
        page.unmark()
        page.tableView(page.list, didSelectRowAt: at(3))
        #expect(page.marked.isEmpty && sent == ["2", "1"])
    }

    @Test func `меню по долгому нажатию — у файлов, и пока ничего не отмечено`() throws {
        func hasMenu(_ row: Int) -> Bool { page.tableView(page.list, contextMenuConfigurationForRowAt: at(row), point: .zero) != nil }
        page.show(try papers(2))
        #expect(!hasMenu(0) && !hasMenu(2) && hasMenu(3))
        page.toggle(try papers(2)[1])
        #expect(!hasMenu(3))
    }

    @Test func `больше десяти не отметить`() throws {
        var counts: [Int?] = []
        page.onMark = { counts.append($0) }
        let all = try papers(12)
        page.show(all)
        all.prefix(11).forEach(page.toggle)
        #expect(page.marked.count == 10 && counts == (1...10).map(Optional.some) + [nil])
        page.toggle(all[3])
        page.toggle(all[10])
        #expect(page.marked.count == 10 && page.marked.last == "11")
    }

    @Test func `файла больше нет — и отметки нет`() throws {
        let all = try papers(3)
        page.show(all)
        all.forEach(page.toggle)
        page.show([all[2], all[0]])
        #expect(page.marked == ["1", "3"])
    }

    @Test func `ищут с одиннадцатого файла`() throws {
        page.show(try papers(10))
        #expect(!page.canSeek)
        page.show(try papers(11))
        #expect(page.canSeek)
    }

    @Test func `поиск — по части имени, большие буквы не важны`() throws {
        page.show([try paper("1", "Счёт января.pdf"), try paper("2", "подсчёт.txt"), try paper("3", "Акт.pdf")])
        let none = try #require(page.subviews.compactMap { $0 as? UILabel }.first)
        for (word, count) in [("", 3), ("  ", 3), ("СЧЁТ", 2), (" акт ", 1), ("нет такого", 0)] {
            page.query = word
            #expect(rows == count && none.isHidden == (count > 0), "\(word)")
        }
        page.query = nil
        #expect(rows == 6 && none.isHidden)
    }

    @Test func `начали искать и раздумали — списки тают друг в друга, а пока набирают — нет`() throws {
        page.show(try papers(12))
        func isMelting() -> Bool {
            defer { page.list.layer.removeAllAnimations() }
            return page.list.layer.animation(forKey: kCATransition)?.duration == 0.2
        }
        var seen: [Bool] = []
        for word in ["", "ф", "фа", nil] as [String?] {
            page.query = word
            seen.append(isMelting())
        }
        #expect(seen == [true, false, false, true])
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
                            outside: { _ in }, paste: { nil }, offer: { _, _, _ in }, gallery: gallery, studio: .stand)
        window.rootViewController = screen
        window.isHidden = false
        screen.warm(origin: URL(string: "http://127.0.0.1:8903/")!, telegram: false)
        window.layoutIfNeeded()
        screen.bridge?.receive(from: "page", "boot", [:])
    }

    private func say(_ type: String, _ words: JSON) { screen.bridge?.receive(from: "page", type, words) }
    private var told: [JSON] { screen.bridge?.backlog.items.filter { $0.type == "attach" }.map(\.data) ?? [] }

    private func press(y: Double = 862, _ text: String = "", names: Bool = false) {
        say("attach", ["op": "open", "rect": ["x": 12, "y": .number(y), "w": 46, "h": 46], "text": .string(text),
                       "fill": "rgba(36, 35, 40, 0.933)", "ink": "rgb(251, 250, 255)", "names": .bool(names)])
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
        gallery.done?(Parcel())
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
        gallery.done?(Parcel())
        keyboard(300)
        #expect(screen.bridge?.backlog.items.last?.type == "kb")
    }

    @Test func `странице — подпись и отправлено ли, до самих файлов`() {
        var given: [URL]?, wordsBefore = 0
        press()
        screen.pick(many: true) { given = $0; wordsBefore = told.count }
        gallery.done?(Parcel(text: "с подписью", files: [URL(fileURLWithPath: "/a.jpg")]))
        #expect(given?.count == 1 && told.last == ["text": "с подписью", "sent": true] && wordsBefore == told.count)
        press()
        screen.pick(many: true) { given = $0 }
        gallery.done?(Parcel(text: "не отправил"))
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
        gallery.done?(Parcel())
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
        gallery.done?(Parcel())
        press()
        gallery.clip = nil
        screen.pick(many: true) { _ in }
        #expect(gallery.clip != nil)
        gallery.done?(Parcel())
        var given: [URL]?
        say("record", ["op": "pick", "id": .number(Double(id))])
        screen.pick(many: false) { given = $0 }
        #expect(given?.first?.lastPathComponent == "\(id)")              // закрыли шторку — дошла и запись
    }

    @Test func `странице говорим, что шторка есть и что посланное она покажет`() {
        let words = Bridge.script(telegram: false)
        #expect(words.contains("'attach'") && words.contains("'files'"))
    }

    @Test func `посланное раньше уходит по номеру, файлов странице не даём`() {
        var given: [URL]? = []
        press("черновик")
        screen.pick(many: true) { given = $0 }
        gallery.done?(Parcel(text: "черновик", again: ["7", "9"], isBare: true))
        #expect(given == nil && told.last == ["text": "черновик", "sent": true, "again": ["7", "9"], "bare": true])
    }

    @Test func `снимки файлами — страница знает, что это документы`() {
        var given: [URL]?
        press()
        screen.pick(many: true) { given = $0 }
        gallery.done?(Parcel(text: "", files: [URL(fileURLWithPath: "/a.heic")], isPaper: true))
        #expect(given?.count == 1 && told.last == ["text": "", "sent": true, "docs": true])
    }

    @Test func `страница называет файлы сама — получает их без расширения, а имена и виды словами; прежняя — как есть`() throws {
        for names in [true, false] {
            let files = ["Акт сверки.pdf", "Без вида", "Звук.WAV"].map(Documents.place)
            for file in files { try Data("%PDF-".utf8).write(to: file) }
            var given: [URL] = []
            press(names: names)
            screen.pick(many: true) { given = $0 ?? [] }
            gallery.done?(Parcel(files: files))
            #expect(given.map(\.lastPathComponent) == (names ? ["0", "1", "2"] : files.map(\.lastPathComponent)))
            #expect(given.allSatisfy { (try? Data(contentsOf: $0))?.count == 5 })
            #expect(told.last?["names"] == (names ? [["name": "Акт сверки.pdf", "type": "application/pdf"], ["name": "Без вида", "type": ""],
                                                     ["name": "Звук.WAV", "type": "audio/wav"]] : .null))
            files.forEach(Documents.forget)
        }
    }

    @Test func `список посланного доходит до открытой шторки, а у следующей — свой`() throws {
        press()
        screen.pick(many: true) { _ in }
        let papers = try #require(gallery.clip).papers
        say("attach", ["op": "files", "files": [["id": "3", "name": "а.pdf", "size": 10, "ts": 5]], "audio": []])
        #expect(papers.sent.map(\.id) == ["3"] && papers.music.isEmpty)
        gallery.done?(Parcel())
        press()
        screen.pick(many: true) { _ in }
        #expect(gallery.clip?.papers !== papers && gallery.clip?.papers.sent.isEmpty == true)
    }

    private func until(_ isTrue: () -> Bool) async throws {
        for _ in 0..<300 where !isTrue() {
            try await Task.sleep(for: .milliseconds(10))
            CFRunLoopWakeUp(CFRunLoopGetMain())
        }
        #expect(isTrue())
    }

    private final class Hand: Gallery {
        var clip: Clip?, done: ((Parcel) -> Void)?, opened = 0, closed = 0
        func open(many: Bool, over screen: UIViewController, _ done: @escaping ([URL]?) -> Void) { opened += 1; done(nil) }
        func attach(_ clip: Clip, over screen: UIViewController, _ done: @escaping (Parcel) -> Void) { (self.clip, self.done) = (clip, done) }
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
        sheet.onDone = { answers.append(($0.isEmpty ? "нет " : "файлы ") + $0.text) }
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
        let sheet = rise(Door(.none, answer: .none), clip), card = try #require(sheet.view.first(AttachTabs.self)?.superview?.superview?.superview)
        try await until { card.layer.animation(forKey: "ride0") != nil }
        let extra = try #require(card.layer.animation(forKey: "ride0") as? CABasicAnimation)
        #expect(extra.isAdditive && extra.fromValue as? Double == -300)
        #expect((card.layer.animation(forKey: "y") as? CABasicAnimation)?.fromValue as? Double == 885)
        sheet.close()
    }

    // MARK: вкладки

    /// Шторка открыта на вкладке «Файл».
    private func files(_ count: Int, _ text: String = "") async throws -> (sheet: AttachScreen, page: PaperPage, tabs: AttachTabs, head: AttachTop) {
        var clip = Clip(text: text)
        clip.papers = Papers()
        let sheet = rise(Door(.none, answer: .none), clip, lens: lens), tabs = try #require(sheet.view.first(AttachTabs.self))
        // Ожидание спрашивает много раз, а нажать надо однажды: второе нажатие раскрывает карточку.
        try await until { if tabs.chosen != 1 { tabs.onTap(1) }; return tabs.chosen == 1 }
        // Список приходит, когда страница уже открыта.
        if count > 0 { clip.papers.take(["files": .array((1...count).map { ["id": .string("\($0)"), "name": .string("файл \($0).pdf"), "size": 2048, "ts": 1] })]) }
        return (sheet, try #require(sheet.view.first(PaperPage.self)), tabs, try #require(sheet.view.first(AttachTop.self)))
    }

    private func press(_ page: PaperPage, _ row: Int) { page.tableView(page.list, didSelectRowAt: IndexPath(row: row, section: 0)) }

    private func sent(_ sheet: AttachScreen) -> () -> [Parcel] {
        final class Box { var all: [Parcel] = [] }
        let box = Box()
        sheet.onDone = { box.all.append($0) }
        return { box.all }
    }

    @Test func `«Файл» — в той же карточке, камера на это время выключена`() async throws {
        let (sheet, page, tabs, head) = try await files(3)
        #expect(root.presentedViewController === sheet && sheet.presentedViewController == nil && page.title == "Файл" && !page.isHidden)
        #expect(head.title.alpha == 0 && page.superview === tabs.superview)
        try await until { sheet.grid.superview?.isHidden == true && lens.log.last == "выключили" }
        tabs.onTap(0)
        #expect(lens.log.last == "включили" && head.title.alpha == 1 && sheet.grid.superview?.isHidden == false)
        try await until { page.isHidden }
        #expect(lens.log.last == "включили")
        sheet.close()
    }

    @Test func `карточка приседает, а вкладки стоят`() async throws {
        let (sheet, _, tabs, _) = try await files(0), card = try #require(tabs.superview?.superview?.superview)
        func way(_ layer: CALayer) throws -> [Double] {
            let both = try #require(layer.animation(forKey: "nod") as? CAAnimationGroup)
            return try #require(both.animations).compactMap { ($0 as? CABasicAnimation)?.toValue as? Double }
        }
        tabs.onTap(2)
        let (down, up) = (try way(card.layer)[0], try way(tabs.layer)[0])
        #expect(down == 10 && abs(down + up * (tabs.superview?.transform.a ?? 0)) < 0.001)
        sheet.close()
    }

    @Test func `быстро по вкладкам — видна последняя, и только она`() async throws {
        let (sheet, _, tabs, head) = try await files(2)
        for index in [2, 0, 1, 0, 2] { tabs.onTap(index) }
        let pages = sheet.view.all(PaperPage.self), hall = try #require(sheet.grid.superview)
        try await until { ([hall] + pages as [UIView]).filter { !$0.isHidden }.count == 1 }
        #expect(pages.first { !$0.isHidden }?.title == "Аудио" && pages.allSatisfy { $0.isHidden || $0.alpha == 1 } && tabs.chosen == 2 && head.find.alpha == 0)
        sheet.close()
    }

    @Test func `второе нажатие на ту же вкладку — во весь рост и к началу`() async throws {
        let (sheet, page, tabs, _) = try await files(40), card = try #require(tabs.superview?.superview?.superview)
        let half = card.frame.minY, full = sheet.view.safeAreaInsets.top + 6
        #expect(half > full + 50)
        page.list.layoutIfNeeded()
        page.list.contentOffset.y = 600
        tabs.onTap(1)
        try await until { abs(card.frame.minY - full) < 1 && page.list.contentOffset.y == -page.list.contentInset.top }
        sheet.close()
    }

    @Test func `нажали на посланное — уходит сразу, набранное остаётся в поле`() async throws {
        let (sheet, page, _, _) = try await files(3, "черновик"), answers = sent(sheet)
        let first = try #require((0..<page.list.numberOfRows(inSection: 0)).first { page.tableView(page.list, heightForRowAt: IndexPath(row: $0, section: 0)) == 64.5 })
        press(page, first + 1)
        #expect(answers() == [Parcel(text: "черновик", again: ["2"], isBare: true)])
        try await until { root.presentedViewController == nil }
    }

    @Test func `отметили несколько — подпись и «Отправить», лупы нет`() async throws {
        let (sheet, page, tabs, head) = try await files(12), answers = sent(sheet)
        let send = try #require(sheet.view.first(SendKey.self)), note = try #require(sheet.view.first(NoteField.self))
        try await until { head.find.alpha == 1 }
        #expect(tabs.alpha == 1 && send.alpha == 0)
        for id in ["5", "2"] { page.toggle(try paper(id, "файл \(id).pdf")) }
        #expect(tabs.alpha == 0 && send.alpha == 1 && note.alpha == 1 && head.find.alpha == 0)
        // Кнопка — внутри строки подписи, а сколько отмечено, сказано рядом с крестиком.
        let wide = sheet.view.bounds.width
        #expect(note.frame.minX == 28 && note.frame.width == wide - 56 && note.frame.height == 40)
        #expect(send.frame == CGRect(x: note.frame.maxX - 43, y: note.frame.maxY - 37, width: 40, height: 34))
        #expect(head.tally.alpha == 1 && head.tally.accessibilityLabel == "Выбрано: 2" && head.tally.frame.minX == 72)
        #expect(!head.tally.isUserInteractionEnabled)                        // смотреть в файлах нечего
        note.words = "две штуки"
        send.sendActions(for: .touchUpInside)
        #expect(answers() == [Parcel(text: "две штуки", again: ["5", "2"])])
        try await until { root.presentedViewController == nil }
    }

    @Test func `сняли все отметки — вкладки вернулись`() async throws {
        let (sheet, page, tabs, head) = try await files(12), file = try paper("5", "файл 5.pdf")
        page.toggle(file)
        page.toggle(file)
        #expect(tabs.alpha == 1 && tabs.isUserInteractionEnabled && head.find.alpha == 1 && head.tally.alpha == 0)
        #expect(tabs.transform == .identity && tabs.frame.width == sheet.view.bounds.width - 34)
        sheet.close()
    }

    @Test func `сняли последнюю отметку и тут же поставили другую — «Отправить» не раздувается`() async throws {
        let (sheet, page, _, _) = try await files(12), send = try #require(sheet.view.first(SendKey.self)), file = try paper("5", "файл 5.pdf")
        let size = { Double(send.layer.presentation()?.affineTransform().a ?? 0) }
        page.toggle(file)
        try await until { size() > 0.95 }
        page.toggle(file)
        try await until { size() < 0.7 }
        page.toggle(file)
        #expect(send.transform == .identity && send.layer.animationKeys()?.filter { $0.hasPrefix("transform") }.count == 1)
        var most = 0.0
        for _ in 0..<40 {
            try await Task.sleep(for: .milliseconds(10))
            most = max(most, size())
        }
        #expect(most > 0.9 && most < 1.01)
        sheet.close()
    }

    @Test func `поиск: поле вместо вкладок, крестик возвращает`() async throws {
        let (sheet, page, tabs, head) = try await files(11), finder = try #require(sheet.view.first(SeekField.self))
        head.find.sendActions(for: .touchUpInside)
        #expect(page.query == "" && finder.alpha == 1 && tabs.alpha == 0 && !tabs.isUserInteractionEnabled && head.find.alpha == 0)
        finder.text.text = "файл 1"
        finder.text.sendActions(for: .editingChanged)
        #expect(page.query == "файл 1" && page.list.numberOfRows(inSection: 0) == 3)        // 1, 10 и 11
        try #require(finder.subviews.compactMap { $0 as? UIButton }.first).sendActions(for: .touchUpInside)
        #expect(page.query == nil && finder.alpha == 0 && tabs.alpha == 1 && tabs.isUserInteractionEnabled && finder.text.text == "")
        sheet.close()
    }

    @Test func `снимки файлами: стрелка ведёт обратно к «Файлу», а не закрывает`() async throws {
        let (sheet, page, tabs, head) = try await files(1), hall = try #require(sheet.grid.superview)
        try await until { hall.isHidden }
        page.onWay(.photos)
        #expect(!hall.isHidden && tabs.chosen == 1 && head.close.accessibilityLabel == "Назад" && head.title.alpha == 1)
        try await until { page.isHidden }
        head.close.sendActions(for: .touchUpInside)
        #expect(!page.isHidden && head.close.accessibilityLabel == "Закрыть" && root.presentedViewController === sheet)
        head.close.sendActions(for: .touchUpInside)
        try await until { root.presentedViewController == nil }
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
    func all<Kind: UIView>(_ kind: Kind.Type) -> [Kind] { [self as? Kind].compactMap(\.self) + subviews.flatMap { $0.all(kind) } }
}

private final class Quiet: Haptics {
    func warm() {}
    func play(_ feel: Feel, _ strength: Double) {}
    func allowWhileRecording() {}
}
