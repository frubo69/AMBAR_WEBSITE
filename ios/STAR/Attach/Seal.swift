import UIKit

/// Знак скрепки внутри шторки, пока та ещё похожа на кнопку: растёт вместе с ней, мутнеет и тает; на обратном пути —
/// проступает мутным и становится чётким уже на месте.
final class Seal {
    static let side = 40.0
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

    /// Тот же рисунок, что у страницы, посередине кнопки. Размытие — тенью от знака, который сам за краем.
    private static func draw(_ ink: UIColor, blur: Double, scale: Double) -> CGImage? {
        let whole = side + 2 * edge, form = UIGraphicsImageRendererFormat()
        form.scale = scale
        return UIGraphicsImageRenderer(size: CGSize(width: whole, height: whole), format: form).image { page in
            let pen = page.cgContext, aside = blur > 0 ? whole * 2 : 0
            if blur > 0 {
                pen.setShadow(offset: CGSize(width: -aside, height: 0), blur: 2 * blur, color: ink.cgColor)
            }
            pen.translateBy(x: whole / 2 + aside, y: whole / 2)
            pen.rotate(by: -.pi / 4)
            pen.addPath(clip)
            pen.setLineWidth(1.67)
            pen.setLineCap(.round)
            pen.setLineJoin(.round)
            pen.setStrokeColor(ink.cgColor)
            pen.strokePath()
        }.cgImage
    }

    /// Скрепка страницы (team_ui/kind.js), середина в нуле: три проволочки вдоль и три поворота.
    private static let clip: CGPath = {
        let path = CGMutablePath(), half = CGFloat.pi / 2
        path.move(to: CGPoint(x: 4.2, y: 8.2))
        path.addArc(center: CGPoint(x: -3.85, y: 0.7), radius: 7.5, startAngle: half, endAngle: -half, clockwise: false)
        path.addArc(center: CGPoint(x: 6.3, y: -1.45), radius: 5.35, startAngle: -half, endAngle: half, clockwise: false)
        path.addArc(center: CGPoint(x: -4, y: 0.85), radius: 3.05, startAngle: half, endAngle: -half, clockwise: false)
        path.addLine(to: CGPoint(x: 4.15, y: -2.2))
        return path
    }()
}
