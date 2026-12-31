import PencilKit
import UIKit

/// Рисунок поверх снимка: карандаш, маркер, ластик. Хранится в точках снимка до обрезки: обрежешь потом иначе — он останется на своём месте.
@available(iOS 18.4, *)
final class DrawView: Editor, PKCanvasViewDelegate {
    enum Brush: Int, CaseIterable {
        case pen, marker, rubber

        /// Толщина от самой тонкой до самой толстой, в точках экрана.
        var width: ClosedRange<Double> {
            switch self {
            case .pen: 2...26
            case .marker: 8...56
            case .rubber: 10...80
            }
        }

        var look: (symbol: String, name: String) {
            switch self {
            case .pen: ("pencil.tip", "Карандаш")
            case .marker: ("highlighter", "Маркер")
            case .rubber: ("eraser", "Ластик")
            }
        }
    }

    /// Чем рисовали в прошлый раз: с тем и откроется.
    private struct Kit {
        var brush = Brush.pen, ink = Brush.pen, paint = 2
        var sizes: [Brush: Double] = [.pen: 0.2, .marker: 0.35, .rubber: 0.35]
    }

    private static var kit = Kit()
    private static let paints = [0xFFFFFF, 0x000000, 0xFF3B30, 0xFF9500, 0xFFCC00, 0x34C759, 0x32ADE6, 0x007AFF, 0xAF52DE].map { UIColor(rgb: $0) }

    /// Своя память штрихов: общая у окна помнит и набранную подпись.
    private final class Canvas: PKCanvasView {
        private let steps = UndoManager()
        override var undoManager: UndoManager? { steps }
    }

    private let picture = UIImageView(), canvas = Canvas()
    /// Снимок, каким он был в просмотре: держит картинку, пока холст проявляет старый рисунок, и возвращает её, если передумали.
    private let cover = UIImageView()
    private let bar = Glass.pane(), weight = UISlider(), sample = UIView()
    private var brushes: [UIButton] = [], steps: [UIButton] = [], dots: [Dot] = []
    private var start = PKDrawing()
    private var isReady = false
    private var fade: Task<Void, Never>?

    override init(_ base: CGImage, _ edit: Edit, _ safe: UIEdgeInsets) {
        super.init(base, edit, safe)
        for part in [picture, canvas, cover] as [UIView] {
            part.contentMode = .scaleToFill
            sheet.addSubview(part)
        }
        canvas.backgroundColor = .clear
        canvas.isOpaque = false
        // Краски — какие есть: в тёмной теме система показала бы чёрное белым.
        canvas.overrideUserInterfaceStyle = .light
        canvas.drawingPolicy = .anyInput
        canvas.isScrollEnabled = false
        canvas.contentInsetAdjustmentBehavior = .never
        canvas.delegate = self
        var plain = edit
        plain.ink = nil
        picture.image = UIImage(cgImage: plain.isInvisible ? base : Develop.render(base, plain, side: Develop.screen) ?? base)
        cover.image = edit.ink == nil ? picture.image : Develop.render(base, edit, side: Develop.screen).map { UIImage(cgImage: $0) }

        brushes = Brush.allCases.map { brush in key(brush.look.symbol, brush.look.name) { $0.pick(brush) } }
        steps = [key("arrow.uturn.backward", "Отменить штрих") { $0.canvas.undoManager?.undo() },
                 key("arrow.uturn.forward", "Вернуть штрих") { $0.canvas.undoManager?.redo() }]
        addSubview(bar)
        dots = Self.paints.enumerated().map { at, paint in
            let dot = Dot(paint)
            dot.addAction(UIAction { [weak self] _ in self?.paint(at) }, for: .touchUpInside)
            addSubview(dot)
            return dot
        }
        weight.minimumValueImage = Self.blot(6)
        weight.maximumValueImage = Self.blot(17)
        weight.tintColor = UIColor(white: 1, alpha: 0.6)
        weight.minimumTrackTintColor = Glass.yellow
        weight.maximumTrackTintColor = UIColor(white: 1, alpha: 0.2)
        weight.accessibilityLabel = "Толщина"
        weight.addAction(UIAction { [weak self] _ in self?.resize() }, for: .valueChanged)
        addSubview(weight)
        sample.isUserInteractionEnabled = false
        sample.layer.borderWidth = 1
        sample.layer.borderColor = UIColor(white: 1, alpha: 0.9).cgColor
        sample.alpha = 0
        addSubview(sample)
        take()
        refresh()
    }

    required init?(coder: NSCoder) { nil }

    private func key(_ symbol: String, _ label: String, _ act: @escaping (DrawView) -> Void) -> UIButton {
        let key = UIButton(type: .custom, primaryAction: UIAction { [weak self] _ in if let self { act(self) } })
        key.setImage(Glyph.symbol(symbol, 19), for: .normal)
        key.tintColor = .white
        key.accessibilityLabel = label
        bar.contentView.addSubview(key)
        return key
    }

    private static func blot(_ side: Double) -> UIImage {
        UIGraphicsImageRenderer(size: CGSize(width: 18, height: 18)).image { $0.cgContext.fillEllipse(in: CGRect(x: 9 - side / 2, y: 9 - side / 2, width: side, height: side)) }
            .withRenderingMode(.alwaysTemplate)
    }

    // MARK: где что стоит

    private var box: CGRect { edit.crop.box(size) }
    override var goal: CGRect { picture.frame }

    override func layoutSubviews() {
        super.layoutSubviews()
        sheet.bounds = bounds
        sheet.center = CGPoint(x: bounds.midX, y: bounds.midY)
        let wide = min(236, row.width - 88 - 24), keys = brushes + steps
        bar.put((bounds.width - wide) / 2, row.minY, wide, 44)
        for (at, key) in keys.enumerated() { key.put(wide / Double(keys.count) * Double(at), 0, wide / Double(keys.count), 44) }
        let step = min(44, (bounds.width - 24) / Double(dots.count)), left = (bounds.width - step * Double(dots.count)) / 2
        for (at, dot) in dots.enumerated() { dot.put(left + step * Double(at), row.minY - 58, step, 44) }
        weight.put(28, row.minY - 98, bounds.width - 56, 34)
        let top = max(safe.top, 14) + 6
        let area = CGRect(x: 0, y: top, width: bounds.width, height: max(60, weight.frame.minY - 10 - top))
        let scale = min(area.width / box.width, area.height / box.height)
        let place = CGRect(x: area.midX - box.width * scale / 2, y: area.midY - box.height * scale / 2, width: box.width * scale, height: box.height * scale)
        guard picture.frame != place else { return }
        for part in [picture, canvas, cover] as [UIView] { part.frame = place }
        guard !isReady else { return }
        isReady = true
        if let ink = edit.ink, let old = try? PKDrawing(data: ink) { canvas.drawing = old.transformed(using: way) }
        start = canvas.drawing
        refresh()
    }

    /// С бумаги рисунка — на экран.
    private var way: CGAffineTransform {
        let paper = long / Edit.paper, scale = picture.frame.width / box.width
        return CGAffineTransform(scaleX: paper, y: paper)
            .concatenating(CGAffineTransform(translationX: -size.width / 2, y: -size.height / 2))
            .concatenating(edit.crop.turn)
            .concatenating(CGAffineTransform(translationX: -box.minX, y: -box.minY))
            .concatenating(CGAffineTransform(scaleX: scale, y: scale))
    }

    override func enter(from place: CGRect) {
        super.enter(from: place)
        UIView.animate(withDuration: 0.1, delay: 0.4, options: .allowUserInteraction) { self.cover.alpha = 0 }
    }

    override func leave(to place: CGRect, _ then: @escaping () -> Void) {
        if isDropped { UIView.animate(withDuration: 0.12) { self.cover.alpha = 1 } }
        super.leave(to: place, then)
    }

    override func result() -> Edit {
        guard canvas.drawing != start else { return edit }
        var new = edit
        new.ink = canvas.drawing.strokes.isEmpty ? nil : canvas.drawing.transformed(using: way.inverted()).dataRepresentation()
        return new
    }

    // MARK: чем рисуем

    private var width: Double {
        let kit = Self.kit, range = kit.brush.width
        return range.lowerBound + (range.upperBound - range.lowerBound) * kit.sizes[kit.brush, default: 0]
    }

    private var paint: UIColor {
        switch Self.kit.brush {
        case .pen: Self.paints[Self.kit.paint]
        case .marker: Self.paints[Self.kit.paint].withAlphaComponent(0.5)
        case .rubber: UIColor(white: 1, alpha: 0.3)
        }
    }

    private func pick(_ brush: Brush) {
        feel(.selection)
        Self.kit.brush = brush
        if brush != .rubber { Self.kit.ink = brush }
        take()
    }

    /// Взяли краску — значит, рисуют: ластик сменяется тем, чем рисовали до него.
    private func paint(_ at: Int) {
        feel(.selection)
        Self.kit.paint = at
        Self.kit.brush = Self.kit.ink
        take()
    }

    private func resize() {
        Self.kit.sizes[Self.kit.brush] = Double(weight.value)
        take()
        show()
    }

    private func take() {
        let kit = Self.kit
        canvas.tool = switch kit.brush {
        case .pen: PKInkingTool(.pen, color: paint, width: width)
        // У системного маркера скошенный кончик: поперёк он тонкий. Нам нужна ровная прозрачная полоса.
        case .marker: PKInkingTool(.monoline, color: paint, width: width)
        case .rubber: PKEraserTool(.bitmap, width: width)
        }
        for (key, brush) in zip(brushes, Brush.allCases) {
            key.tintColor = brush == kit.brush ? Glass.yellow : .white
            key.accessibilityTraits = brush == kit.brush ? [.button, .selected] : .button
        }
        for (at, dot) in dots.enumerated() { dot.isSelected = at == kit.paint && kit.brush != .rubber }
        weight.value = Float(kit.sizes[kit.brush, default: 0])
    }

    /// Пока тянут толщину, посреди снимка видно, какой будет след.
    private func show() {
        sample.bounds.size = CGSize(width: width, height: width)
        sample.center = CGPoint(x: picture.frame.midX, y: picture.frame.midY)
        sample.layer.cornerRadius = width / 2
        sample.backgroundColor = paint
        sample.alpha = 1
        fade?.cancel()
        fade = Task { [weak self] in
            repeat { guard (try? await Task.sleep(for: .seconds(0.3))) != nil else { return } } while self?.weight.isTracking ?? false
            UIView.animate(withDuration: 0.2) { self?.sample.alpha = 0 }
        }
    }

    private func refresh() {
        for (key, isOn) in zip(steps, [canvas.undoManager?.canUndo ?? false, canvas.undoManager?.canRedo ?? false]) {
            key.isEnabled = isOn
            key.alpha = isOn ? 1 : 0.35
        }
    }

    func canvasViewDrawingDidChange(_ canvas: PKCanvasView) { DispatchQueue.main.async { self.refresh() } }

    /// Краска.
    private final class Dot: UIControl {
        private let paint = CALayer(), ring = CALayer()

        init(_ color: UIColor) {
            super.init(frame: .zero)
            paint.backgroundColor = color.cgColor
            paint.borderColor = UIColor(white: 1, alpha: 0.35).cgColor
            paint.borderWidth = 1
            ring.borderColor = UIColor.white.cgColor
            ring.borderWidth = 2
            ring.opacity = 0
            layer.addSublayer(paint)
            layer.addSublayer(ring)
            isAccessibilityElement = true
            accessibilityTraits = .button
            accessibilityLabel = color.accessibilityName
        }

        required init?(coder: NSCoder) { nil }

        override var isSelected: Bool { didSet { ring.opacity = isSelected ? 1 : 0 } }

        override func layoutSubviews() {
            super.layoutSubviews()
            for (part, side) in [(paint, 24.0), (ring, 33.0)] {
                part.frame = CGRect(x: (bounds.width - side) / 2, y: (bounds.height - side) / 2, width: side, height: side)
                part.cornerRadius = side / 2
            }
        }
    }
}
