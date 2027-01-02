import Photos
import UIKit

/// Три клетки в ряд. Первая — камера, вдвое выше остальных.
final class AttachLayout: UICollectionViewLayout {
    static let gap = 1.0
    private var width = 0.0, count = 0
    private(set) var side = 0.0

    static func side(in width: Double) -> Double { (width - gap * 2) / 3 }

    override func prepare() {
        super.prepare()
        width = Double(collectionView?.bounds.width ?? 0)
        count = collectionView?.numberOfItems(inSection: 0) ?? 0
        side = Self.side(in: width)
    }

    func frame(_ item: Int) -> CGRect {
        let step = side + Self.gap
        guard item > 0 else { return CGRect(x: 0, y: 0, width: side, height: side * 2 + Self.gap) }
        let photo = item - 1
        // Рядом с камерой по две, дальше — по три.
        let (row, column) = photo < 4 ? (photo / 2, photo % 2 + 1) : ((photo - 4) / 3 + 2, (photo - 4) % 3)
        return CGRect(x: Double(column) * step, y: Double(row) * step, width: side, height: side)
    }

    override var collectionViewContentSize: CGSize {
        CGSize(width: width, height: count == 0 ? 0 : max(frame(0).maxY, frame(count - 1).maxY))
    }

    override func layoutAttributesForItem(at path: IndexPath) -> UICollectionViewLayoutAttributes? {
        let place = UICollectionViewLayoutAttributes(forCellWith: path)
        place.frame = frame(path.item)
        return place
    }

    override func layoutAttributesForElements(in rect: CGRect) -> [UICollectionViewLayoutAttributes]? {
        guard count > 0, side > 0 else { return [] }
        let step = side + Self.gap
        let first = max(0, Int(rect.minY / step)), last = max(0, Int(rect.maxY / step))
        // Ряд 0 и 1 — по две, ряд n ≥ 2 начинается с фото 4 + (n − 2) · 3.
        let from = first < 2 ? 0 : 5 + (first - 2) * 3
        let to = last < 2 ? 4 : 4 + (last - 1) * 3
        guard from < count else { return [] }
        return (from...min(to, count - 1)).compactMap { layoutAttributesForItem(at: IndexPath(item: $0, section: 0)) }
    }

    override func shouldInvalidateLayout(forBoundsChange bounds: CGRect) -> Bool { bounds.width != width }
}

/// Кружок выбора: пустой, а у выбранного — синий с номером по порядку или с галочкой.
final class Tick: UIControl {
    private let ring = CAShapeLayer(), fill = CAShapeLayer()
    private let number = UILabel(), check: UIImageView?
    private let size: Double
    private(set) var order = 0

    init(_ size: Double, isCheck: Bool = false) {
        self.size = size
        let mark = UIImage(systemName: "checkmark", withConfiguration: UIImage.SymbolConfiguration(pointSize: size * 0.48, weight: .bold))
        check = isCheck ? UIImageView(image: mark) : nil
        super.init(frame: CGRect(x: 0, y: 0, width: size, height: size))
        ring.fillColor = nil
        ring.strokeColor = UIColor.white.cgColor
        ring.lineWidth = 1.5
        ring.shadowOpacity = 0.25
        ring.shadowRadius = 1
        ring.shadowOffset = .zero
        fill.fillColor = Glass.blue.cgColor
        fill.transform = CATransform3DMakeScale(0, 0, 1)
        number.textColor = .white
        number.font = .systemFont(ofSize: size * 0.58, weight: .semibold)
        number.textAlignment = .center
        number.adjustsFontSizeToFitWidth = true
        layer.addSublayer(fill)
        layer.addSublayer(ring)
        number.isHidden = isCheck
        addSubview(number)
        if let check {
            check.tintColor = .white
            check.contentMode = .center
            check.alpha = 0
            addSubview(check)
        }
        accessibilityLabel = "Выбрать"
        isAccessibilityElement = true
    }

    required init?(coder: NSCoder) { nil }

    override var intrinsicContentSize: CGSize { CGSize(width: size, height: size) }

    override func layoutSubviews() {
        super.layoutSubviews()
        let circle = CGRect(x: 0, y: 0, width: size, height: size)
        for shape in [ring, fill] {
            shape.bounds = circle
            shape.position = CGPoint(x: bounds.midX, y: bounds.midY)
        }
        ring.path = UIBezierPath(ovalIn: circle.insetBy(dx: 0.75, dy: 0.75)).cgPath
        ring.shadowPath = ring.path?.copy(strokingWithWidth: 1.5, lineCap: .butt, lineJoin: .miter, miterLimit: 1)
        fill.path = UIBezierPath(ovalIn: circle.insetBy(dx: 1, dy: 1)).cgPath
        number.frame = bounds.insetBy(dx: 3, dy: 0)
        check?.frame = bounds
    }

    /// 0 — не выбран.
    func set(_ order: Int, animated: Bool) {
        let was = self.order
        self.order = order
        accessibilityTraits = order > 0 ? [.button, .selected] : .button
        accessibilityValue = order > 0 ? "\(order)" : nil
        if order > 0 { number.text = "\(order)" }
        guard (was > 0) != (order > 0) else { return }
        let to = order > 0 ? CATransform3DIdentity : CATransform3DMakeScale(0.001, 0.001, 1)
        let from = fill.presentation()?.transform ?? fill.transform
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        fill.transform = to
        CATransaction.commit()
        let show = { [number, check] in for face in [number, check] { face?.alpha = order > 0 ? 1 : 0 } }
        guard animated else { return show() }
        let move = CASpringAnimation(perceptualDuration: 0.32, bounce: order > 0 ? 0.35 : 0)
        move.keyPath = "transform"
        move.fromValue = from
        move.toValue = to
        fill.add(move, forKey: "fill")
        UIView.animate(withDuration: 0.16, animations: show)
        guard order > 0 else { return }
        let jump = CASpringAnimation(perceptualDuration: 0.4, bounce: 0.45)
        jump.keyPath = "transform.scale"
        jump.fromValue = 0.8
        jump.toValue = 1
        layer.add(jump, forKey: "jump")
    }
}

/// Снимок или ролик в сетке.
@available(iOS 18.4, *)
final class PhotoCell: UICollectionViewCell {
    let picture = UIImageView()
    let tick = Tick(25)
    private let time = UILabel(), shade = CAGradientLayer()
    private var request: PHImageRequestID?
    private(set) var asset: PHAsset?
    var onTick: () -> Void = {}

    override init(frame: CGRect) {
        super.init(frame: frame)
        contentView.clipsToBounds = true
        contentView.backgroundColor = UIColor(white: 0.13, alpha: 1)
        picture.contentMode = .scaleAspectFill
        picture.clipsToBounds = true
        shade.colors = [UIColor.clear.cgColor, UIColor(white: 0, alpha: 0.45).cgColor]
        time.font = .monospacedDigitSystemFont(ofSize: 12, weight: .semibold)
        time.textColor = .white
        contentView.addSubview(picture)
        contentView.layer.addSublayer(shade)
        contentView.addSubview(time)
        contentView.addSubview(tick)
        tick.addAction(UIAction { [weak self] _ in self?.onTick() }, for: .touchUpInside)
    }

    required init?(coder: NSCoder) { nil }

    override func layoutSubviews() {
        super.layoutSubviews()
        picture.frame = contentView.bounds
        let width = bounds.width, height = bounds.height
        // Кружок 25, а попасть можно в угол 44 на 44.
        tick.put(width - 44 + 5.5, -5.5, 44, 44)
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        shade.frame = CGRect(x: 0, y: height - 30, width: width, height: 30)
        CATransaction.commit()
        time.sizeToFit()
        time.frame.origin = CGPoint(x: width - time.bounds.width - 6, y: height - time.bounds.height - 4)
    }

    override func prepareForReuse() {
        super.prepareForReuse()
        asset = nil
        picture.image = nil
        picture.isHidden = false
    }

    func show(_ asset: PHAsset, from shelf: Shelf, side: Double, edited: UIImage?, order: Int) {
        if let request { shelf.forget(request) }
        self.asset = asset
        request = nil
        let isFilm = asset.mediaType == .video
        shade.isHidden = !isFilm
        time.isHidden = !isFilm
        if isFilm { time.text = Self.clock(asset.duration); setNeedsLayout() }
        tick.set(order, animated: false)
        accessibilityLabel = isFilm ? "Видео" : "Фото"
        if let edited { return picture.image = edited }
        let id = asset.localIdentifier
        request = shelf.thumb(asset, side: side) { [weak self] image in
            guard let self, self.asset?.localIdentifier == id else { return }
            picture.image = image
        }
    }

    static func clock(_ seconds: Double) -> String {
        let all = Int(seconds.rounded())
        return all < 3600 ? String(format: "%d:%02d", all / 60, all % 60) : String(format: "%d:%02d:%02d", all / 3600, all / 60 % 60, all % 60)
    }
}

/// Клетка живой камеры: картинку даёт камера, она же потом уезжает с ней на весь экран.
final class CameraCell: UICollectionViewCell {
    /// Чем кончилось в прошлый раз: мутная картинка на месте живой, пока камера просыпается.
    static var last: UIImage?
    private let past = UIImageView()
    private let icon = UIImageView(image: UIImage(systemName: "camera.fill", withConfiguration: UIImage.SymbolConfiguration(pointSize: 26, weight: .regular)))

    override init(frame: CGRect) {
        super.init(frame: frame)
        contentView.clipsToBounds = true
        contentView.backgroundColor = UIColor(white: 0.1, alpha: 1)
        icon.tintColor = UIColor(white: 1, alpha: 0.7)
        icon.contentMode = .center
        contentView.addSubview(icon)
        past.contentMode = .scaleAspectFill
        past.image = Self.last
        contentView.addSubview(past)
        isAccessibilityElement = true
        accessibilityLabel = "Камера"
        accessibilityTraits = .button
    }

    required init?(coder: NSCoder) { nil }

    override func layoutSubviews() {
        super.layoutSubviews()
        icon.frame = contentView.bounds
        past.frame = contentView.bounds
        for view in contentView.subviews where view !== icon && view !== past { contentView.hold(view) }
    }

    /// Поставить сюда живую картинку — под рамку клетки.
    func host(_ live: UIView) {
        live.isUserInteractionEnabled = false
        contentView.hold(live)
    }
}
