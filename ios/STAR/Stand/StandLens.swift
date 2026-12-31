#if STAND
import UIKit

/// Камера стенда: у симулятора её нет, а микрофон мака трогать нельзя. Картинка рисованная и живая — видно, что она
/// едет, а не стоит; снимок — она же, файлом.
final class StandLens: Lens {
    let view = UIView()
    private(set) var sight: Sight?
    var onSight: (Sight?) -> Void = { _ in }
    var onLast: (UIImage) -> Void = { _ in }
    private let sky = CAGradientLayer(), ball = CALayer()
    private var isFront = false, zoomed = 1.0
    private(set) static var log: [String] = []

    init() {
        view.clipsToBounds = true
        view.layer.addSublayer(sky)
        ball.backgroundColor = UIColor(rgb: 0xF2C230).cgColor
        view.layer.addSublayer(ball)
    }

    private func lay() {
        let size = CGSize(width: UIScreen.main.bounds.width, height: UIScreen.main.bounds.width * 16 / 9)
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        sky.frame = CGRect(origin: .zero, size: size)
        sky.colors = (isFront ? [0x6B3FA0, 0x2C5364] : [0x1D6FA5, 0x4E7F4B]).map { UIColor(rgb: $0).cgColor }
        let side = 90 * zoomed
        ball.bounds = CGRect(x: 0, y: 0, width: side, height: side)
        ball.cornerRadius = side / 2
        ball.position = CGPoint(x: size.width / 2, y: size.height / 2)
        CATransaction.commit()
        guard ball.animation(forKey: "go") == nil else { return }
        let go = CABasicAnimation(keyPath: "transform.translation.x")
        go.fromValue = -110
        go.toValue = 110
        go.duration = 1.6
        go.autoreverses = true
        go.repeatCount = .infinity
        go.timingFunction = CAMediaTimingFunction(name: .easeInEaseOut)
        go.isRemovedOnCompletion = false
        ball.add(go, forKey: "go")
    }

    private func tell() {
        sight = Sight(isFront: isFront, zooms: isFront ? [1] : [0.5, 1, 2, 8], most: 40, hasFlash: !isFront)
        onSight(sight)
    }

    func start() {
        Self.log.append("старт")
        Task {
            try? await Task.sleep(for: .seconds(0.35))      // настоящая поднимается не сразу
            lay()
            tell()
        }
    }
    func stop() {
        Self.log.append("стоп")
        sight = nil
        onLast(UIGraphicsImageRenderer(size: CGSize(width: 60, height: 80)).image { page in
            UIColor(rgb: 0x2A5A6A).setFill()
            page.fill(CGRect(x: 0, y: 0, width: 60, height: 80))
        })
    }
    func flip() {
        isFront.toggle()
        zoomed = 1
        Task { try? await Task.sleep(for: .seconds(0.25)); lay(); tell() }
    }
    func zoom(_ times: Double, smooth: Bool) { zoomed = times; lay() }
    func focus(_ point: CGPoint) { Self.log.append("фокус") }

    func shoot(flash: Bool) async -> URL? {
        Self.log.append("снимок")
        let size = CGSize(width: 1200, height: 1600), form = UIGraphicsImageRendererFormat()
        form.scale = 1
        let picture = UIGraphicsImageRenderer(size: size, format: form).image { page in
            UIColor(rgb: isFront ? 0x4C4A82 : 0x357778).setFill()
            page.fill(CGRect(origin: .zero, size: size))
            UIColor(rgb: 0xF2C230).setFill()
            page.cgContext.fillEllipse(in: CGRect(x: 480, y: 680, width: 240, height: 240))
            UIColor(rgb: 0xE05555).setFill()
            page.fill(CGRect(x: 0, y: 0, width: 160, height: 160))      // угол: видно, где верх
        }
        let place = Documents.place("Фото.jpg")
        return (try? picture.jpegData(compressionQuality: 0.9)?.write(to: place)) == nil ? nil : place
    }

    /// Готовый ролик, который «снимет» камера стенда.
    static var film: URL?
    private var end: ((URL?) -> Void)?
    func film(_ isOn: Bool) { Self.log.append(isOn ? "видео" : "фото"); lay(); tell() }
    func record(light: Bool, _ done: @escaping (URL?) -> Void) { Self.log.append("запись"); end = done }
    func stopRecording() {
        let done = end
        end = nil
        guard let film = Self.film else { done?(nil); return }
        let place = Documents.place("Видео.mov")
        done?((try? FileManager.default.copyItem(at: film, to: place)) == nil ? nil : place)
    }
}
#endif
