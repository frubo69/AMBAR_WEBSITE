import LiveKitWebRTC
import UIKit

/// Слой во весь экран, который не перехватывает касаний: ими занята страница.
final class VideoLayer: UIView {
    init() {
        super.init(frame: .zero)
        isUserInteractionEnabled = false
        backgroundColor = .clear
        clipsToBounds = true
    }

    @available(*, unavailable) required init?(coder: NSCoder) { nil }
}

/// Прямоугольник с кадрами одной стороны. Пока кадров нет — тёмный.
final class VideoPane: UIView {
    private(set) var canvas: LKRTCMTLVideoView?
    var isMirrored = false { didSet { mirror() } }

    init() {
        super.init(frame: .zero)
        isHidden = true
        isUserInteractionEnabled = false
        clipsToBounds = true
        backgroundColor = UIColor(red: 0x19 / 255, green: 0x17 / 255, blue: 0x20 / 255, alpha: 1)
    }

    @available(*, unavailable) required init?(coder: NSCoder) { nil }

    /// Холст каждый раз новый: на прежнем остался бы последний кадр прошлого включения.
    func open() -> LKRTCMTLVideoView {
        canvas?.removeFromSuperview()
        let view = LKRTCMTLVideoView(frame: bounds)
        view.videoContentMode = .scaleAspectFill
        addSubview(view)
        canvas = view
        mirror()
        return view
    }

    func close() {
        canvas?.removeFromSuperview()
        canvas = nil
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        canvas?.bounds = bounds
        canvas?.center = CGPoint(x: bounds.midX, y: bounds.midY)
    }

    private func mirror() {
        canvas?.transform = isMirrored ? CGAffineTransform(scaleX: -1, y: 1) : .identity
    }
}

/// Кадры звонка: под прозрачной страницей, а у свёрнутого звонка — над ней. Где именно, говорит страница.
final class VideoStage {
    let under = VideoLayer()
    let over = VideoLayer()
    let peer = VideoPane()
    let local = VideoPane()

    init() {
        local.isMirrored = true
        under.addSubview(peer)
        under.addSubview(local)
    }

    /// `layout {peer, local, top}`: прямоугольники в точках от угла страницы. Приходит на каждом кадре движения —
    /// поэтому без анимации: движение уже есть в самих числах.
    func layout(_ fields: Fields) {
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        UIView.performWithoutAnimation {
            place(peer, fields["peer"] ?? .null)
            place(local, fields["local"] ?? .null)
            let top = fields["top"]?.string == "peer" ? peer : local
            top.superview?.bringSubviewToFront(top)
        }
        CATransaction.commit()
    }

    func clear() { layout([:]) }

    private func place(_ pane: VideoPane, _ spot: JSON) {
        guard let x = spot["x"].double, let y = spot["y"].double, let w = spot["w"].double, let h = spot["h"].double,
              w > 0, h > 0 else {
            pane.isHidden = true
            return
        }
        let side = spot["over"].isTrue ? over : under
        if pane.superview !== side { side.addSubview(pane) }
        pane.frame = CGRect(x: x, y: y, width: w, height: h)
        pane.layer.cornerRadius = min(spot["r"].double ?? 0, min(w, h) / 2)
        if pane === local { pane.isMirrored = spot["mirror"].isTrue }
        pane.isHidden = false
    }
}
