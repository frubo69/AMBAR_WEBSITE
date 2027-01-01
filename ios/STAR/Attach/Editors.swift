import UIKit

/// Правка поверх просмотра. Снимок приезжает на своё место из просмотра и туда же уезжает.
@available(iOS 18.4, *)
class Editor: UIView {
    let base: CGImage, safe: UIEdgeInsets
    var edit: Edit
    var feel: (Feel) -> Void = { _ in }
    /// Нет правок — передумал.
    var onDone: (Edit?) -> Void = { _ in }
    /// Всё, что изображает снимок: оно и летит.
    let sheet = UIView()
    let cancel: UIButton, ready: UIButton
    private let back = UIView()
    private var isOver = false
    /// Передумали: на выходе снимок должен стать прежним.
    private(set) var isDropped = false

    var size: CGSize { CGSize(width: base.width, height: base.height) }
    var long: Double { max(size.width, size.height) }

    init(_ base: CGImage, _ edit: Edit, _ safe: UIEdgeInsets) {
        self.base = base
        self.edit = edit
        self.safe = safe
        var leave: () -> Void = {}, done: () -> Void = {}
        cancel = Glass.key("xmark", 18, .medium, label: "Отменить") { leave() }
        ready = Glass.key("checkmark", 18, .semibold, label: "Готово") { done() }
        ready.configuration?.baseForegroundColor = Glass.yellow
        super.init(frame: .zero)
        back.backgroundColor = .black
        for part in [back, sheet, cancel, ready] { addSubview(part) }
        leave = { [weak self] in self?.finish(nil) }
        done = { [weak self] in if let self { finish(result()) } }
        accessibilityViewIsModal = true
    }

    required init?(coder: NSCoder) { nil }

    /// Где снимок стоит во время правки, в точках редактора.
    var goal: CGRect { sheet.frame }
    func result() -> Edit { edit }

    private func finish(_ edit: Edit?) {
        guard !isOver else { return }
        isOver = true
        isDropped = edit == nil
        isUserInteractionEnabled = false
        feel(edit == nil ? .light : .success)
        onDone(edit)
    }

    /// Нижний ряд: слева — отменить, справа — готово; посередине место редактора.
    var row: CGRect {
        let low = bounds.height - max(12, safe.bottom - 8.7)
        return CGRect(x: 25.7, y: low - 44, width: bounds.width - 51.4, height: 44)
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        back.frame = bounds
        cancel.put(row.minX, row.minY, 44, 44)
        ready.put(row.maxX - 44, row.minY, 44, 44)
    }

    private func lay(over place: CGRect) -> CGAffineTransform {
        let goal = goal
        guard goal.width > 0, goal.height > 0 else { return .identity }
        let scale = max(place.width / goal.width, place.height / goal.height)
        let away = CGPoint(x: goal.midX - sheet.center.x, y: goal.midY - sheet.center.y)
        return CGAffineTransform(translationX: place.midX - goal.midX + away.x * (1 - scale), y: place.midY - goal.midY + away.y * (1 - scale)).scaledBy(x: scale, y: scale)
    }

    private var others: [UIView] { subviews.filter { $0 !== sheet && $0 !== back } }

    func enter(from place: CGRect) {
        let transform = lay(over: place), parts = others
        sheet.transform = transform
        parts.forEach { $0.alpha = 0 }
        UIView.animate(springDuration: 0.32, bounce: 0) { self.sheet.transform = .identity }
        UIView.animate(withDuration: 0.2, delay: 0.06, options: .allowUserInteraction) { parts.forEach { $0.alpha = 1 } }
    }

    func leave(to place: CGRect, _ then: @escaping () -> Void) {
        let transform = lay(over: place), parts = others
        back.isHidden = true
        UIView.animate(withDuration: 0.12) { parts.forEach { $0.alpha = 0 } }
        UIView.animate(springDuration: 0.28, bounce: 0) { self.sheet.transform = transform } completion: { _ in then() }
    }
}

// MARK: - обрезка

/// Рамка стоит на месте, снимок под ней ездит, крутится и растёт; за края рамку тянут.
@available(iOS 18.4, *)
final class CropView: Editor, UIGestureRecognizerDelegate {
    private var crop: Crop
    /// Рамка сейчас и та, что человек выбрал сам: наклон её ужимает, а вернётся к нулю — вернёт.
    private var box: CGRect, wish: CGRect
    private var ratio: Double?
    private let picture = UIImageView(), dial = TiltDial(), bar = Glass.pane()
    private let shades = (0..<4).map { _ in UIView() }, frameView = CropFrame()
    private var keys: [UIButton] = []
    /// Пока тянут за край, снимок стоит, едет рамка.
    private var eye: (scale: Double, middle: CGPoint)?
    private var grip: (edges: UIRectEdge, box: CGRect)?
    private var pinch: CGRect?
    private var down = CGPoint.zero
    private static let canvas = 1000.0

    /// Стороны снимка в долях длинной.
    private var sides: CGSize { CGSize(width: size.width / long, height: size.height / long) }

    override init(_ base: CGImage, _ edit: Edit, _ safe: UIEdgeInsets) {
        crop = edit.crop
        let long = Double(max(base.width, base.height))
        let whole = edit.crop.box(CGSize(width: Double(base.width) / long, height: Double(base.height) / long))
        box = whole
        wish = whole
        super.init(base, edit, safe)
        picture.bounds = CGRect(x: 0, y: 0, width: sides.width * Self.canvas, height: sides.height * Self.canvas)
        picture.layer.allowsEdgeAntialiasing = true
        var plain = edit
        plain.crop = Crop()
        picture.image = UIImage(cgImage: plain.isInvisible ? base : Develop.render(base, plain, side: Develop.screen) ?? base)
        sheet.addSubview(picture)
        for shade in shades {
            shade.backgroundColor = .black
            shade.isUserInteractionEnabled = false
            sheet.addSubview(shade)
        }
        addSubview(frameView)
        dial.set(crop.tilt)
        dial.onTurn = { [weak self] in self?.tilt($0) }
        dial.onTouch = { [weak self] in self?.frameView.show(grid: $0) }
        dial.feel = { [weak self] in self?.feel(.selection) }
        addSubview(dial)
        addSubview(bar)
        bringSubviewToFront(cancel)
        bringSubviewToFront(ready)
        let acts: [(String, String, () -> Void)] = [
            ("rotate.left", "Повернуть", { [weak self] in self?.turnLeft() }),
            ("arrow.left.and.right.righttriangle.left.righttriangle.right", "Отразить", { [weak self] in self?.mirror() }),
            ("aspectratio", "Стороны", {}),
            ("arrow.counterclockwise", "Вернуть как было", { [weak self] in self?.restore() }),
        ]
        keys = acts.map { symbol, label, act in
            let key = UIButton(type: .custom, primaryAction: UIAction { _ in act() })
            key.setImage(Glyph.symbol(symbol, 19), for: .normal)
            key.tintColor = .white
            key.accessibilityLabel = label
            bar.contentView.addSubview(key)
            return key
        }
        keys[2].showsMenuAsPrimaryAction = true
        ratios()

        let pan = UIPanGestureRecognizer(target: self, action: #selector(panned)), squeeze = UIPinchGestureRecognizer(target: self, action: #selector(pinched))
        for gesture in [pan, squeeze] as [UIGestureRecognizer] {
            gesture.delegate = self
            addGestureRecognizer(gesture)
        }
    }

    required init?(coder: NSCoder) { nil }

    override func result() -> Edit {
        var new = edit
        let whole = Crop(turns: crop.turns, isFlipped: crop.isFlipped).box(sides)
        // Рамка во весь снимок — это «без рамки»: иначе отправили бы пересжатый, ничего не поменяв.
        let isWhole = crop.tilt == 0 && abs(box.width - whole.width) < 0.002 && abs(box.height - whole.height) < 0.002
        crop.frame = isWhole ? nil : box
        new.crop = crop
        return new
    }

    /// Куда вписываем рамку.
    private var area: CGRect {
        let top = max(safe.top, 14) + 16, low = row.minY - 112
        return CGRect(x: 22, y: top, width: bounds.width - 44, height: max(60, low - top))
    }

    private var sight: (scale: Double, middle: CGPoint) {
        eye ?? (min(area.width / box.width, area.height / box.height), CGPoint(x: box.midX, y: box.midY))
    }

    override var goal: CGRect { spot(box) }

    private func spot(_ box: CGRect) -> CGRect {
        let (scale, middle) = sight
        return CGRect(x: area.midX + (box.minX - middle.x) * scale, y: area.midY + (box.minY - middle.y) * scale, width: box.width * scale, height: box.height * scale)
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        sheet.bounds = bounds
        sheet.center = CGPoint(x: bounds.midX, y: bounds.midY)
        dial.put(0, row.minY - 86, bounds.width, 66)
        let wide = min(236, row.width - 88 - 24)
        bar.put((bounds.width - wide) / 2, row.minY, wide, 44)
        for (at, key) in keys.enumerated() { key.put(wide / 4 * Double(at), 0, wide / 4, 44) }
        lay()
    }

    /// Срезанное видно только здесь: на входе оно проступает из чёрного, на выходе в него уходит.
    private func dim(_ isBlack: Bool) { shades.forEach { $0.alpha = isBlack ? 1 : 0.62 } }

    override func enter(from place: CGRect) {
        super.enter(from: place)
        dim(true)
        UIView.animate(withDuration: 0.2, delay: 0.06, options: .allowUserInteraction) { self.dim(false) }
    }

    override func leave(to place: CGRect, _ then: @escaping () -> Void) {
        if isDropped {
            let isTurned = crop.isFlipped != edit.crop.isFlipped
            crop = edit.crop
            eye = nil
            take(crop.box(sides))
            isTurned ? lay() : animate(0.28)
        }
        UIView.animate(withDuration: 0.12) { self.dim(true) }
        super.leave(to: place, then)
    }

    private func lay() {
        let (scale, middle) = sight, spot = spot(box), far = 2000.0
        picture.center = CGPoint(x: area.midX - middle.x * scale, y: area.midY - middle.y * scale)
        picture.transform = crop.turn.scaledBy(x: scale / Self.canvas, y: scale / Self.canvas)
        frameView.frame = spot.insetBy(dx: -CropFrame.rim, dy: -CropFrame.rim)
        shades[0].put(-far, spot.minY - far, bounds.width + far * 2, far)
        shades[1].put(-far, spot.maxY, bounds.width + far * 2, far)
        shades[2].put(spot.minX - far, spot.minY, far, spot.height)
        shades[3].put(spot.maxX, spot.minY, far, spot.height)
        let isPlain = crop.isPlain && box == Crop().box(sides)
        keys[3].isEnabled = !isPlain
        keys[3].alpha = isPlain ? 0.35 : 1
    }

    private func animate(_ time: Double = 0.32) {
        UIView.animate(springDuration: time, bounce: 0, options: [.beginFromCurrentState, .allowUserInteraction]) {
            self.lay()
            self.frameView.layoutIfNeeded()
        }
    }

    private func take(_ box: CGRect) {
        self.box = crop.fit(box, in: sides)
        wish = self.box
    }

    // MARK: кнопки

    private func tilt(_ angle: Double) {
        crop.tilt = angle
        box = crop.fit(wish, in: sides)
        lay()
    }

    private func turnLeft() {
        feel(.light)
        crop.frame = box
        crop.turnLeft()
        ratio = ratio.map { 1 / $0 }
        take(crop.frame ?? box)
        animate()
    }

    private func mirror() {
        feel(.light)
        crop.frame = box
        crop.mirror()
        take(crop.frame ?? box)
        dial.set(crop.tilt)
        UIView.transition(with: self, duration: 0.2, options: [.transitionCrossDissolve, .allowUserInteraction]) { self.lay() }
    }

    private func restore() {
        feel(.light)
        crop = Crop()
        ratio = nil
        take(crop.box(sides))
        dial.set(0)
        ratios()
        animate()
    }

    private func ratios() {
        let own = crop.turns % 2 == 0 ? size.width / size.height : size.height / size.width
        let all: [(String, Double?)] = [("Свободно", nil), ("Как у снимка", own), ("Квадрат", 1), ("3 : 4", 0.75), ("4 : 3", 4 / 3), ("9 : 16", 9.0 / 16), ("16 : 9", 16.0 / 9)]
        keys[2].menu = UIMenu(options: .singleSelection, children: all.map { name, sides in
            UIAction(title: name, state: ratio == sides ? .on : .off) { [weak self] _ in
                guard let self else { return }
                feel(.selection)
                ratio = sides
                ratios()
                guard let sides else { return }
                // Рамка той же площади, но других сторон — вокруг прежней середины.
                let field = box.width * box.height, height = (field / sides).squareRoot(), width = height * sides
                take(CGRect(x: box.midX - width / 2, y: box.midY - height / 2, width: width, height: height))
                animate()
            }
        })
        keys[2].tintColor = ratio == nil ? .white : Glass.yellow
    }

    // MARK: пальцы

    func gestureRecognizer(_ one: UIGestureRecognizer, shouldRecognizeSimultaneouslyWith other: UIGestureRecognizer) -> Bool { true }

    /// Куда лёг палец. Движение узнаётся позже, и быстрый палец к тому времени уже далеко от угла, за который взялись.
    func gestureRecognizer(_ gesture: UIGestureRecognizer, shouldReceive touch: UITouch) -> Bool {
        if gesture.numberOfTouches == 0 { down = touch.location(in: self) }
        return true
    }

    override func gestureRecognizerShouldBegin(_ gesture: UIGestureRecognizer) -> Bool {
        let point = gesture.location(in: self)
        return point.y < dial.frame.minY && !dial.isMoving
    }

    @objc func panned(_ pan: UIPanGestureRecognizer) {
        let shift = pan.translation(in: self)
        switch pan.state {
        case .began:
            let edges = edges(at: down)
            grip = (edges, box)
            if !edges.isEmpty { eye = sight }
            frameView.show(grid: true)
        case .changed:
            guard let grip, pinch == nil else { return }
            let move = CGPoint(x: shift.x / sight.scale, y: shift.y / sight.scale)
            if grip.edges.isEmpty { box = crop.fit(grip.box.offsetBy(dx: -move.x, dy: -move.y), in: sides) }
            else { box = pull(grip.box, grip.edges, move) }
            wish = box
            lay()
        case .ended, .cancelled, .failed:
            grip = nil
            eye = nil
            frameView.show(grid: false)
            animate()
        default: break
        }
    }

    @objc private func pinched(_ squeeze: UIPinchGestureRecognizer) {
        switch squeeze.state {
        case .began:
            pinch = box
            eye = nil
            frameView.show(grid: true)
        case .changed:
            guard let old = pinch, grip?.edges.isEmpty ?? true else { return }
            let least = 60 / max(1, long), scale = max(squeeze.scale, 0.05)
            let width = max(least, old.width / scale), height = width * old.height / old.width
            box = crop.fit(CGRect(x: box.midX - width / 2, y: box.midY - height / 2, width: width, height: height), in: sides)
            wish = box
            lay()
        case .ended, .cancelled, .failed:
            pinch = nil
            if let grip { self.grip = (grip.edges, box) }
            frameView.show(grid: false)
            animate()
        default: break
        }
    }

    private func edges(at point: CGPoint) -> UIRectEdge {
        let spot = spot(box), reach = 26.0
        guard spot.insetBy(dx: -reach, dy: -reach).contains(point) else { return [] }
        var edges: UIRectEdge = []
        if abs(point.x - spot.minX) < reach { edges.insert(.left) } else if abs(point.x - spot.maxX) < reach { edges.insert(.right) }
        if abs(point.y - spot.minY) < reach { edges.insert(.top) } else if abs(point.y - spot.maxY) < reach { edges.insert(.bottom) }
        return edges
    }

    /// Тянут за край: он идёт за пальцем, пока под ним есть снимок.
    private func pull(_ old: CGRect, _ edges: UIRectEdge, _ move: CGPoint) -> CGRect {
        let least = 0.08
        var left = old.minX, right = old.maxX, top = old.minY, low = old.maxY
        if edges.contains(.left) { left = min(old.maxX - least, old.minX + move.x) }
        if edges.contains(.right) { right = max(old.minX + least, old.maxX + move.x) }
        if edges.contains(.top) { top = min(old.maxY - least, old.minY + move.y) }
        if edges.contains(.bottom) { low = max(old.minY + least, old.maxY + move.y) }
        var new = CGRect(x: left, y: top, width: right - left, height: low - top)
        if let ratio {
            // Стороны связаны: вторая идёт за первой, а противоположный край стоит.
            let isTall = edges.isSubset(of: [.top, .bottom])
            let width = isTall ? new.height * ratio : new.width, height = width / ratio
            new = CGRect(x: edges.contains(.left) ? old.maxX - width : isTall ? old.midX - width / 2 : old.minX,
                         y: edges.contains(.top) ? old.maxY - height : edges.isSubset(of: [.left, .right]) ? old.midY - height / 2 : old.minY,
                         width: width, height: height)
        }
        // За край снимка рамка не выходит: ищем, докуда можно дойти по этой же дороге.
        guard !isInside(new) else { return new }
        var good = 0.0, bad = 1.0
        for _ in 0..<14 {
            let half = (good + bad) / 2
            isInside(Self.mix(old, new, half)) ? (good = half) : (bad = half)
        }
        return Self.mix(old, new, good)
    }

    private func isInside(_ box: CGRect) -> Bool {
        let fit = crop.fit(box, in: sides)
        return abs(fit.minX - box.minX) < 1e-6 && abs(fit.minY - box.minY) < 1e-6 && abs(fit.width - box.width) < 1e-6
    }

    private static func mix(_ one: CGRect, _ two: CGRect, _ part: Double) -> CGRect {
        CGRect(x: one.minX + (two.minX - one.minX) * part, y: one.minY + (two.minY - one.minY) * part,
               width: one.width + (two.width - one.width) * part, height: one.height + (two.height - one.height) * part)
    }
}

/// Рамка обрезки: углы, края и сетка на время движения.
final class CropFrame: UIView {
    static let rim = 3.0
    private let line = UIView(), corners = CAShapeLayer(), lines = (0..<4).map { _ in UIView() }

    init() {
        super.init(frame: .zero)
        isUserInteractionEnabled = false
        line.layer.borderColor = UIColor.white.cgColor
        line.layer.borderWidth = 1
        addSubview(line)
        for one in lines {
            one.backgroundColor = UIColor(white: 1, alpha: 0.55)
            one.alpha = 0
            addSubview(one)
        }
        for at in 0..<8 {
            let mark = UIView()
            mark.backgroundColor = .white
            mark.tag = at + 1
            addSubview(mark)
        }
    }

    required init?(coder: NSCoder) { nil }

    func show(grid: Bool) { UIView.animate(withDuration: 0.18) { self.lines.forEach { $0.alpha = grid ? 1 : 0 } } }

    override func layoutSubviews() {
        super.layoutSubviews()
        let rim = Self.rim, box = bounds.insetBy(dx: rim, dy: rim), size = 20.0
        line.frame = box
        for at in 0..<2 {
            lines[at].put(box.minX + box.width / 3 * Double(at + 1), box.minY, 0.7, box.height)
            lines[at + 2].put(box.minX, box.minY + box.height / 3 * Double(at + 1), box.width, 0.7)
        }
        for at in 0..<4 {
            let isRight = at % 2 == 1, isLow = at > 1
            viewWithTag(at * 2 + 1)?.put(isRight ? bounds.width - size : 0, isLow ? bounds.height - rim : 0, size, rim)
            viewWithTag(at * 2 + 2)?.put(isRight ? bounds.width - rim : 0, isLow ? bounds.height - size : 0, rim, size)
        }
    }
}

/// Линейка наклона: крутят пальцем, у нуля чуть придерживает.
final class TiltDial: UIView, UIScrollViewDelegate {
    var onTurn: (Double) -> Void = { _ in }
    var onTouch: (Bool) -> Void = { _ in }
    var feel: () -> Void = {}
    private let scroll = UIScrollView(), ruler = UIImageView(), mark = UIView(), word = UILabel()
    private static let step = 7.0, most = 45
    private var degrees = 0.0, last = 0
    /// Линейку двигаем мы, а не палец: никому об этом не говорим.
    private var isSetting = false

    var isMoving: Bool { scroll.isDragging }

    init() {
        super.init(frame: .zero)
        let step = Self.step, most = Self.most
        ruler.image = UIGraphicsImageRenderer(size: CGSize(width: step * Double(most * 2) + 2, height: 16)).image { page in
            for at in 0...most * 2 {
                let isBig = (at - most) % 15 == 0
                UIColor(white: 1, alpha: isBig ? 0.95 : 0.4).setFill()
                page.fill(CGRect(x: Double(at) * step + 0.5, y: isBig ? 0 : 4, width: 1, height: isBig ? 16 : 8))
            }
        }
        ruler.sizeToFit()
        scroll.showsHorizontalScrollIndicator = false
        scroll.decelerationRate = .fast
        scroll.delegate = self
        scroll.addSubview(ruler)
        mark.backgroundColor = Glass.yellow
        mark.isUserInteractionEnabled = false
        word.font = .monospacedDigitSystemFont(ofSize: 13, weight: .semibold)
        word.textAlignment = .center
        for part in [scroll, mark, word] { addSubview(part) }
        addGestureRecognizer(UITapGestureRecognizer(target: self, action: #selector(tapped)))
        isAccessibilityElement = true
        accessibilityLabel = "Наклон"
        accessibilityTraits = .adjustable
        write(0)
    }

    required init?(coder: NSCoder) { nil }

    private var angle: Double { Double(scroll.contentOffset.x + scroll.contentInset.left) / Self.step - Double(Self.most) }

    func set(_ radians: Double) {
        degrees = radians * 180 / .pi
        last = Int(degrees.rounded())
        write(degrees)
        turn()
    }

    private func turn() {
        isSetting = true
        scroll.contentOffset.x = (degrees + Double(Self.most)) * Self.step - scroll.contentInset.left
        isSetting = false
    }

    private func write(_ degrees: Double) {
        let whole = Int(degrees.rounded())
        word.text = "\(whole)°"
        word.textColor = whole == 0 ? UIColor(white: 1, alpha: 0.7) : Glass.yellow
        accessibilityValue = word.text
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        word.put(0, 0, bounds.width, 18)
        mark.put(bounds.width / 2 - 1, 30, 2, 24)
        guard scroll.frame.width != bounds.width else { return }
        isSetting = true                                    // новая ширина сама сдвигает линейку к краю
        scroll.put(0, 22, bounds.width, 40)
        ruler.frame.origin = CGPoint(x: -0.5, y: 12)
        scroll.contentSize = CGSize(width: Self.step * Double(Self.most * 2), height: 40)
        scroll.contentInset = UIEdgeInsets(top: 0, left: bounds.width / 2, bottom: 0, right: bounds.width / 2)
        turn()
    }

    @objc private func tapped() {
        guard last != 0 else { return }
        scroll.setContentOffset(CGPoint(x: Double(Self.most) * Self.step - scroll.contentInset.left, y: 0), animated: true)
    }

    override func accessibilityIncrement() { set(Double(min(45, last + 1)) * .pi / 180); onTurn(Double(last) * .pi / 180) }
    override func accessibilityDecrement() { set(Double(max(-45, last - 1)) * .pi / 180); onTurn(Double(last) * .pi / 180) }

    func scrollViewDidScroll(_ scroll: UIScrollView) {
        guard !isSetting else { return }
        let now = max(-45, min(45, angle))
        degrees = abs(now) < 0.6 ? 0 : now
        let whole = Int(degrees.rounded())
        if whole != last {
            last = whole
            if whole % 5 == 0 { feel() }
        }
        write(degrees)
        onTurn(degrees * .pi / 180)
    }

    func scrollViewWillBeginDragging(_ scroll: UIScrollView) { onTouch(true) }
    func scrollViewDidEndDragging(_ scroll: UIScrollView, willDecelerate: Bool) { if !willDecelerate { onTouch(false) } }
    func scrollViewDidEndDecelerating(_ scroll: UIScrollView) { onTouch(false) }

    func scrollViewWillEndDragging(_ scroll: UIScrollView, withVelocity velocity: CGPoint, targetContentOffset: UnsafeMutablePointer<CGPoint>) {
        let degrees = Double(targetContentOffset.pointee.x + scroll.contentInset.left) / Self.step - Double(Self.most)
        let goal = abs(degrees) < 2 ? 0 : degrees.rounded()
        targetContentOffset.pointee.x = (goal + Double(Self.most)) * Self.step - scroll.contentInset.left
    }
}

// MARK: - свет и цвет

/// Ползунки. Снимок перерисовывается сразу, без очереди: показываем только последнее.
@available(iOS 18.4, *)
final class TuneView: Editor {
    private let picture = UIImageView(), list = UIScrollView()
    private let again = UIButton(type: .custom), pane = Glass.pane()
    private var rows: [TuneRow] = []
    private var isDrawing = false, isStale = false
    private var first: UIImage?

    override init(_ base: CGImage, _ edit: Edit, _ safe: UIEdgeInsets) {
        super.init(base, edit, safe)
        picture.contentMode = .scaleToFill
        // До первого ползунка — ровно то, что было в просмотре.
        first = Develop.render(base, edit, side: Self.side).map { UIImage(cgImage: $0) } ?? UIImage(cgImage: base)
        picture.image = first
        sheet.addSubview(picture)
        rows = Tune.Dial.allCases.map { dial in
            let row = TuneRow(dial, edit.tune[dial])
            row.onMove = { [weak self] value in
                guard let self else { return }
                self.edit.tune[dial] = value
                self.draw()
            }
            row.feel = { [weak self] in self?.feel(.selection) }
            list.addSubview(row)
            return row
        }
        list.showsVerticalScrollIndicator = false
        list.delaysContentTouches = false
        addSubview(list)
        again.setImage(Glyph.symbol("arrow.counterclockwise", 19), for: .normal)
        again.tintColor = .white
        again.accessibilityLabel = "Вернуть как было"
        again.addAction(UIAction { [weak self] _ in self?.restore() }, for: .touchUpInside)
        pane.contentView.addSubview(again)
        addSubview(pane)
        // Палец на снимке — показать, как было.
        let hold = UILongPressGestureRecognizer(target: self, action: #selector(held))
        hold.minimumPressDuration = 0.12
        sheet.addGestureRecognizer(hold)
        draw()
    }

    required init?(coder: NSCoder) { nil }

    private static let side = 1300.0
    private var box: CGRect { edit.crop.box(size) }
    override var goal: CGRect { picture.frame }

    override func layoutSubviews() {
        super.layoutSubviews()
        sheet.bounds = bounds
        sheet.center = CGPoint(x: bounds.midX, y: bounds.midY)
        pane.put((bounds.width - 64) / 2, row.minY, 64, 44)
        again.frame = pane.bounds
        let line = 42.0, all = line * Double(rows.count), room = min(all, bounds.height * 0.36)
        list.put(0, row.minY - 14 - room, bounds.width, room)
        list.contentSize = CGSize(width: bounds.width, height: all)
        for (at, one) in rows.enumerated() { one.put(0, line * Double(at), bounds.width, line) }
        let top = max(safe.top, 14) + 6
        let area = CGRect(x: 12, y: top, width: bounds.width - 24, height: max(60, list.frame.minY - 14 - top))
        let scale = min(area.width / box.width, area.height / box.height)
        picture.put(area.midX - box.width * scale / 2, area.midY - box.height * scale / 2, box.width * scale, box.height * scale)
    }

    override func leave(to place: CGRect, _ then: @escaping () -> Void) {
        if isDropped { UIView.transition(with: picture, duration: 0.15, options: .transitionCrossDissolve) { self.picture.image = self.first } }
        super.leave(to: place, then)
    }

    private func draw() {
        again.isEnabled = !edit.tune.isPlain
        again.alpha = edit.tune.isPlain ? 0.35 : 1
        guard !isDrawing else { return isStale = true }
        isDrawing = true
        isStale = false
        let base = base, edit = edit
        Task { [weak self] in
            let look = await Develop.draft(base, edit, side: Self.side)
            guard let self else { return }
            isDrawing = false
            if let look, !isHeld, !isDropped { picture.image = UIImage(cgImage: look) }
            if isStale { draw() }
        }
    }

    private func restore() {
        feel(.light)
        edit.tune = Tune()
        rows.forEach { $0.set(0) }
        draw()
    }

    private var isHeld = false

    @objc private func held(_ hold: UILongPressGestureRecognizer) {
        switch hold.state {
        case .began:
            isHeld = true
            feel(.soft)
            var before = edit
            before.tune = Tune()
            let base = base
            Task { [weak self] in
                let look = await Develop.draft(base, before, side: Self.side)
                if let self, isHeld, let look { picture.image = UIImage(cgImage: look) }
            }
        case .ended, .cancelled, .failed:
            isHeld = false
            draw()
        default: break
        }
    }
}

/// Имя, ползунок, число.
final class TuneRow: UIView {
    var onMove: (Double) -> Void = { _ in }
    var feel: () -> Void = {}
    private let name = UILabel(), slider = Slide(), number = UILabel()

    init(_ dial: Tune.Dial, _ value: Double) {
        super.init(frame: .zero)
        name.text = dial.name
        name.font = .systemFont(ofSize: 14, weight: .medium)
        name.textColor = .white
        name.adjustsFontSizeToFitWidth = true
        number.font = .monospacedDigitSystemFont(ofSize: 14, weight: .medium)
        number.textAlignment = .right
        slider.minimumValue = dial.isTwoSided ? -1 : 0
        slider.maximumValue = 1
        slider.accessibilityLabel = dial.name
        slider.addAction(UIAction { [weak self] _ in self?.moved() }, for: .valueChanged)
        for part in [name, slider, number] { addSubview(part) }
        set(value)
    }

    required init?(coder: NSCoder) { nil }

    func set(_ value: Double) {
        slider.value = Float(value)
        write(value)
    }

    private func moved() {
        var value = Double(slider.value)
        if abs(value) < 0.03 { value = 0 }
        if value == 0, number.text != "0" { feel() }
        write(value)
        onMove(value)
    }

    private func write(_ value: Double) {
        let whole = Int((value * 100).rounded())
        number.text = whole > 0 ? "+\(whole)" : "\(whole)".replacingOccurrences(of: "-", with: "−")
        number.textColor = whole == 0 ? UIColor(white: 1, alpha: 0.5) : Glass.yellow
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        name.put(20, 0, 108, bounds.height)
        number.put(bounds.width - 64, 0, 44, bounds.height)
        slider.put(134, (bounds.height - 32) / 2, bounds.width - 134 - 72, 32)
    }

    /// Закрашен от нуля: у двустороннего ноль посередине, и на нём полоса пустая. Системный красит от левого края.
    private final class Slide: UISlider {
        private let rail = CALayer(), fill = CALayer()

        init() {
            super.init(frame: .zero)
            minimumTrackTintColor = .clear
            maximumTrackTintColor = .clear
            rail.backgroundColor = UIColor(white: 1, alpha: 0.2).cgColor
            fill.backgroundColor = Glass.yellow.cgColor
            layer.insertSublayer(rail, at: 0)
            layer.insertSublayer(fill, above: rail)
            addAction(UIAction { [weak self] _ in self?.paint() }, for: .valueChanged)
        }

        required init?(coder: NSCoder) { nil }

        override var value: Float { didSet { paint() } }

        override func layoutSubviews() {
            super.layoutSubviews()
            paint()
        }

        private func paint() {
            let track = trackRect(forBounds: bounds)
            let line = CGRect(x: track.minX, y: bounds.midY - 3, width: track.width, height: 6)
            let ends = [0, value].map { thumbRect(forBounds: bounds, trackRect: track, value: $0).midX }
            CATransaction.begin()
            CATransaction.setDisableActions(true)
            rail.frame = line
            fill.frame = CGRect(x: ends.min()!, y: line.minY, width: abs(ends[1] - ends[0]), height: 6)
            rail.cornerRadius = 3
            fill.cornerRadius = 3
            CATransaction.commit()
        }
    }
}
