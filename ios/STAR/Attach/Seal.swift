import UIKit

/// Знак скрепки внутри шторки, пока та ещё похожа на кнопку: растёт вместе с ней, мутнеет и тает; на обратном пути —
/// проступает мутным и становится чётким уже на месте.
final class Seal {
    static let side = 45.0
    /// Насколько размыт каждый слой, в точках кнопки.
    private static let blurs = [0, 1.2, 3, 6.0]
    private static let edge = 20.0

    let layer = CALayer()
    private let faces: [CALayer]

    init(ink: UIColor, scale: Double) {
        faces = Self.blurs.map { blur in
            let face = CALayer()
            face.contents = Self.draw(ink, blur: blur, scale: scale)
            face.contentsScale = scale
            face.frame = CGRect(x: -Self.edge, y: -Self.edge, width: Self.side + 2 * Self.edge, height: Self.side + 2 * Self.edge)
            face.opacity = 0
            return face
        }
        layer.bounds = CGRect(x: 0, y: 0, width: Self.side, height: Self.side)
        faces.forEach(layer.addSublayer)
    }

    /// Ушёл в шторку: через 17 мс уже мутный, через 50 его нет.
    func melt() {
        play([[1, 0, 0, 0, 0], [0, 0.15, 0, 0, 0], [0, 0.42, 0.1, 0, 0], [0, 0.1, 0.32, 0.12, 0]], for: 4 * Morph.step)
    }

    /// Проступил: на 100-й миллисекунде — пятно, к 230-й — чёткий.
    func settle() {
        let time = 14 * Morph.step
        //          0  17 33 50 67 83   100   117   133   150  167  183  200  217  233
        play([
            [0, 0, 0, 0, 0, 0, 0, 0, 0, 0.05, 0.2, 0.45, 0.7, 0.9, 1],
            [0, 0, 0, 0, 0, 0, 0, 0, 0.25, 0.6, 0.65, 0.45, 0.25, 0.1, 0],
            [0, 0, 0, 0, 0, 0, 0.1, 0.45, 0.55, 0.25, 0.05, 0, 0, 0, 0],
            [0, 0, 0, 0, 0, 0.2, 0.75, 0.4, 0.05, 0, 0, 0, 0, 0, 0],
        ], for: time)
    }

    /// Каждый слой остаётся таким, каким его оставила дорожка.
    private func play(_ tracks: [[Double]], for time: Double) {
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        for (face, track) in zip(faces, tracks) {
            face.opacity = Float(track.last ?? 0)
            face.play("opacity", track, for: time)
        }
        CATransaction.commit()
    }

    /// Тот же рисунок, что у страницы: 23 точки посередине кнопки. Размытие — тенью от знака, который сам за краем.
    private static func draw(_ ink: UIColor, blur: Double, scale: Double) -> CGImage? {
        let whole = side + 2 * edge, form = UIGraphicsImageRendererFormat()
        form.scale = scale
        return UIGraphicsImageRenderer(size: CGSize(width: whole, height: whole), format: form).image { page in
            let pen = page.cgContext, aside = blur > 0 ? whole * 2 : 0
            if blur > 0 {
                pen.setShadow(offset: CGSize(width: -aside, height: 0), blur: 2 * blur, color: ink.cgColor)
            }
            pen.translateBy(x: edge + (side - 23) / 2 + aside, y: edge + (side - 23) / 2)
            pen.scaleBy(x: 23 / 24, y: 23 / 24)
            pen.addPath(clip)
            pen.setLineWidth(1.85)
            pen.setLineCap(.round)
            pen.setLineJoin(.round)
            pen.setStrokeColor(ink.cgColor)
            pen.strokePath()
        }.cgImage
    }

    /// Знак `Paperclip` из набора страницы, поле 24 × 24: три проволочки и три поворота.
    private static let clip: CGPath = {
        let path = CGMutablePath()
        path.move(to: CGPoint(x: 16, y: 6))
        path.addLine(to: CGPoint(x: 7.586, y: 14.586))
        turn(path, from: CGPoint(x: 7.586, y: 14.586), to: CGPoint(x: 10.415, y: 17.415), radius: 2, isBig: false, isRight: false)
        path.addLine(to: CGPoint(x: 18.829, y: 8.829))
        turn(path, from: CGPoint(x: 18.829, y: 8.829), to: CGPoint(x: 13.172, y: 3.172), radius: 4, isBig: true, isRight: false)
        path.addLine(to: CGPoint(x: 4.793, y: 11.723))
        turn(path, from: CGPoint(x: 4.793, y: 11.723), to: CGPoint(x: 13.278, y: 20.208), radius: 6, isBig: true, isRight: false)
        path.addLine(to: CGPoint(x: 21.657, y: 11.657))
        return path
    }()

    /// Дуга, как её пишут в SVG: по двум концам и радиусу.
    private static func turn(_ path: CGMutablePath, from: CGPoint, to: CGPoint, radius: Double, isBig: Bool, isRight: Bool) {
        let dx = (from.x - to.x) / 2, dy = (from.y - to.y) / 2, half = dx * dx + dy * dy
        let round = max(radius, half.squareRoot())
        let rise = (max(0, round * round - half) / max(half, 0.0001)).squareRoot() * (isBig == isRight ? -1 : 1)
        let center = CGPoint(x: (from.x + to.x) / 2 + rise * dy, y: (from.y + to.y) / 2 - rise * dx)
        path.addArc(center: center, radius: round, startAngle: atan2(from.y - center.y, from.x - center.x),
                    endAngle: atan2(to.y - center.y, to.x - center.x), clockwise: !isRight)
    }
}
