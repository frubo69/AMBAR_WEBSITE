import UIKit

/// Вкладка файлов: откуда взять новый и что уже посылали. Размеры и цвета — телеграма, с записи владельца.
final class PaperPage: UIView {
    enum Way: CaseIterable { case photos, files, scan }

    static let paint = UIColor(rgb: 0x1A191C)
    let list = UITableView(frame: .zero, style: .plain)
    var onWay: (Way) -> Void = { _ in }
    /// Нажали на файл: уходит сразу.
    var onSend: (Paper) -> Void = { _ in }
    /// Отметили или сняли; сколько теперь отмечено. Нельзя больше — `nil`.
    var onMark: (Int?) -> Void = { _ in }
    /// Листают. Шторка едет за пальцем вместе со списком.
    weak var scroller: (any UIScrollViewDelegate)?

    private enum Line: Equatable { case way(Way), head, paper(Paper) }

    let title: String
    private let ways: [Way], header: String, isMusic: Bool
    private var papers: [Paper] = [], lines: [Line] = []
    private(set) var marked: [String] = []
    private let none = UILabel()
    /// Что ищут; `nil` — не ищут.
    var query: String? {
        didSet {
            guard query != oldValue else { return }
            if (query == nil) != (oldValue == nil) { melt() }
            refresh()
        }
    }

    init(_ title: String, _ ways: [Way], header: String, isMusic: Bool = false) {
        (self.title, self.ways, self.header, self.isMusic) = (title, ways, header, isMusic)
        super.init(frame: .zero)
        backgroundColor = Self.paint
        list.backgroundColor = .clear
        list.separatorStyle = .none
        list.contentInsetAdjustmentBehavior = .never
        list.sectionHeaderTopPadding = 0
        list.estimatedRowHeight = 0
        list.contentInset.top = AttachTop.height
        list.contentOffset.y = -AttachTop.height
        list.tableHeaderView = UIView(frame: CGRect(x: 0, y: 0, width: 1, height: 24))
        list.showsVerticalScrollIndicator = false
        list.alwaysBounceVertical = true
        list.keyboardDismissMode = .onDrag
        list.hideEdges()
        list.dataSource = self
        list.delegate = self
        for (kind, name) in [(WayRow.self, "way"), (HeadRow.self, "head"), (PaperRow.self, "paper")] as [(UITableViewCell.Type, String)] {
            list.register(kind, forCellReuseIdentifier: name)
        }
        none.text = "Нет результатов"
        none.font = .systemFont(ofSize: 17)
        none.textColor = UIColor(rgb: 0x8D8E93)
        none.textAlignment = .center
        none.isHidden = true
        addSubview(list)
        addSubview(none)
        lines = ways.map(Line.way)
    }

    required init?(coder: NSCoder) { nil }

    override func layoutSubviews() {
        super.layoutSubviews()
        list.frame = bounds
        none.put(0, AttachTop.height + 60, bounds.width, 24)
    }

    /// Ищут, когда есть в чём: как в телеграме, с одиннадцатого файла.
    var canSeek: Bool { papers.count > 10 }

    /// Список пришёл — или пришёл новый. Первый проступает.
    func show(_ new: [Paper]) {
        guard new != papers else { return }
        let isFirst = papers.isEmpty
        papers = new
        marked.removeAll { id in !new.contains { $0.id == id } }
        refresh()
        guard isFirst, window != nil, !isHidden else { return }
        list.layoutIfNeeded()
        let fresh = list.visibleCells.filter { !($0 is WayRow) }
        fresh.forEach { $0.alpha = 0 }
        UIView.animate(withDuration: 0.25, delay: 0, options: .allowUserInteraction) { fresh.forEach { $0.alpha = 1 } }
    }

    private func refresh() {
        if let query {
            let word = query.trimmingCharacters(in: .whitespaces)
            lines = papers.filter { word.isEmpty || $0.name.localizedCaseInsensitiveContains(word) }.map(Line.paper)
        } else {
            lines = ways.map(Line.way) + (papers.isEmpty ? [] : [.head]) + papers.map(Line.paper)
        }
        none.isHidden = query == nil || !lines.isEmpty
        list.reloadData()
    }

    /// Список поиска проступает поверх прежнего и так же уходит: 0,2 секунды, как в телеграме.
    private func melt() {
        let fade = CATransition()
        fade.duration = 0.2
        fade.timingFunction = CAMediaTimingFunction(name: .easeInEaseOut)
        list.layer.add(fade, forKey: kCATransition)
    }

    /// Снять все отметки.
    func unmark() {
        guard !marked.isEmpty else { return }
        marked = []
        remark()
    }

    func toggle(_ paper: Paper) {
        if let at = marked.firstIndex(of: paper.id) { marked.remove(at: at) }
        else if marked.count < Parcel.most { marked.append(paper.id) }
        else { return onMark(nil) }
        remark()
        onMark(marked.count)
    }

    private func remark() {
        UIView.animate(springDuration: 0.32, bounce: 0, options: [.beginFromCurrentState, .allowUserInteraction]) {
            for case let row as PaperRow in self.list.visibleCells {
                row.mark(row.paper.map { self.marked.contains($0.id) } ?? false, isMarking: !self.marked.isEmpty, animated: true)
            }
        }
    }
}

extension PaperPage: UITableViewDataSource, UITableViewDelegate {
    func tableView(_ list: UITableView, numberOfRowsInSection section: Int) -> Int { lines.count }

    func tableView(_ list: UITableView, heightForRowAt path: IndexPath) -> CGFloat {
        switch lines[path.row] {
        case .way: 54
        case .head: 58.5
        case .paper: 64.5
        }
    }

    func tableView(_ list: UITableView, cellForRowAt path: IndexPath) -> UITableViewCell {
        // Карточка — ряды одного рода подряд: у первого и последнего круглые углы.
        func isSame(_ step: Int) -> Bool {
            guard lines.indices.contains(path.row + step) else { return false }
            return switch (lines[path.row], lines[path.row + step]) {
            case (.way, .way), (.paper, .paper): true
            default: false
            }
        }
        switch lines[path.row] {
        case .way(let way):
            let row = list.dequeueReusableCell(withIdentifier: "way", for: path) as! WayRow
            row.show(way)
            row.seat(isFirst: !isSame(-1), isLast: !isSame(1))
            return row
        case .head:
            let row = list.dequeueReusableCell(withIdentifier: "head", for: path) as! HeadRow
            row.word.text = header.uppercased()
            return row
        case .paper(let paper):
            let row = list.dequeueReusableCell(withIdentifier: "paper", for: path) as! PaperRow
            row.show(paper, isMusic ? PaperIcon.music : PaperIcon.image(paper.kind))
            row.seat(isFirst: !isSame(-1), isLast: !isSame(1))
            row.mark(marked.contains(paper.id), isMarking: !marked.isEmpty, animated: false)
            return row
        }
    }

    func tableView(_ list: UITableView, shouldHighlightRowAt path: IndexPath) -> Bool { lines[path.row] != .head }

    func tableView(_ list: UITableView, didSelectRowAt path: IndexPath) {
        list.deselectRow(at: path, animated: true)
        switch lines[path.row] {
        case .way(let way): onWay(way)
        case .head: break
        case .paper(let paper): marked.isEmpty ? onSend(paper) : toggle(paper)
        }
    }

    /// Подержали — можно отметить несколько и послать вместе.
    func tableView(_ list: UITableView, contextMenuConfigurationForRowAt path: IndexPath, point: CGPoint) -> UIContextMenuConfiguration? {
        guard case .paper(let paper) = lines[path.row], marked.isEmpty else { return nil }
        return UIContextMenuConfiguration(identifier: path as NSIndexPath) { nil } actionProvider: { [weak self] _ in
            UIMenu(children: [UIAction(title: "Выбрать", image: UIImage(systemName: "checkmark.circle")) { _ in self?.toggle(paper) }])
        }
    }

    func tableView(_ list: UITableView, previewForHighlightingContextMenuWithConfiguration menu: UIContextMenuConfiguration) -> UITargetedPreview? { lift(menu) }
    func tableView(_ list: UITableView, previewForDismissingContextMenuWithConfiguration menu: UIContextMenuConfiguration) -> UITargetedPreview? { lift(menu) }

    /// Поднимается сам ряд, а не полоса во весь экран.
    private func lift(_ menu: UIContextMenuConfiguration) -> UITargetedPreview? {
        guard let path = menu.identifier as? IndexPath, let row = list.cellForRow(at: path) as? PaperRow, row.window != nil else { return nil }
        let look = UIPreviewParameters()
        look.visiblePath = UIBezierPath(roundedRect: row.plate.bounds, cornerRadius: 18)
        look.backgroundColor = PlateRow.fill
        return UITargetedPreview(view: row.plate, parameters: look)
    }

    func scrollViewDidScroll(_ scroll: UIScrollView) { scroller?.scrollViewDidScroll?(scroll) }

    func scrollViewWillEndDragging(_ scroll: UIScrollView, withVelocity velocity: CGPoint, targetContentOffset: UnsafeMutablePointer<CGPoint>) {
        scroller?.scrollViewWillEndDragging?(scroll, withVelocity: velocity, targetContentOffset: targetContentOffset)
    }
}

// MARK: - ряды

/// Ряд на карточке.
class PlateRow: UITableViewCell {
    static let fill = UIColor(rgb: 0x262528), held = UIColor(rgb: 0x39383B)
    let plate = UIView()
    private let line = UIView()
    /// Откуда начинается черта под рядом.
    var left = 0.0

    override init(style: UITableViewCell.CellStyle, reuseIdentifier: String?) {
        super.init(style: style, reuseIdentifier: reuseIdentifier)
        backgroundColor = .clear
        selectionStyle = .none
        plate.backgroundColor = Self.fill
        plate.clipsToBounds = true
        plate.layer.cornerCurve = .continuous
        line.backgroundColor = UIColor(rgb: 0x38373A)
        contentView.addSubview(plate)
        plate.addSubview(line)
    }

    required init?(coder: NSCoder) { nil }

    func seat(isFirst: Bool, isLast: Bool) {
        var corners: CACornerMask = []
        if isFirst { corners.formUnion([.layerMinXMinYCorner, .layerMaxXMinYCorner]) }
        if isLast { corners.formUnion([.layerMinXMaxYCorner, .layerMaxXMaxYCorner]) }
        plate.layer.maskedCorners = corners
        plate.layer.cornerRadius = corners.isEmpty ? 0 : 26
        line.isHidden = isLast
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        plate.put(16, 0, bounds.width - 32, bounds.height)
        let thin = 1 / max(1, traitCollection.displayScale)
        line.put(left, bounds.height - thin, plate.bounds.width - left - 16, thin)
    }

    override func setHighlighted(_ isOn: Bool, animated: Bool) {
        super.setHighlighted(isOn, animated: animated)
        UIView.animate(withDuration: isOn ? 0 : 0.3, delay: 0, options: [.beginFromCurrentState, .allowUserInteraction]) {
            self.plate.backgroundColor = isOn ? Self.held : Self.fill
        }
    }
}

/// «Выбрать из Галереи» и другие.
private final class WayRow: PlateRow {
    private let icon = UIImageView(), word = UILabel()

    override init(style: UITableViewCell.CellStyle, reuseIdentifier: String?) {
        super.init(style: style, reuseIdentifier: reuseIdentifier)
        left = 60
        icon.contentMode = .center
        icon.tintColor = Glass.tint
        word.textColor = Glass.tint
        word.font = .systemFont(ofSize: 19)
        plate.addSubview(icon)
        plate.addSubview(word)
        isAccessibilityElement = true
        accessibilityTraits = .button
    }

    required init?(coder: NSCoder) { nil }

    func show(_ way: PaperPage.Way) {
        switch way {
        case .photos: (word.text, icon.image) = ("Выбрать из Галереи", Self.picture)
        case .files: (word.text, icon.image) = ("Выбрать из файлов", Self.symbol("cloud", 20))
        case .scan: (word.text, icon.image) = ("Сканировать документ", Self.symbol("doc.viewfinder", 20))
        }
        accessibilityLabel = word.text
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        icon.put(10, 0, 40, bounds.height)
        word.put(left, 0, plate.bounds.width - left - 12, bounds.height)
    }

    private static func symbol(_ name: String, _ size: Double) -> UIImage? {
        UIImage(systemName: name, withConfiguration: UIImage.SymbolConfiguration(pointSize: size, weight: .regular))
    }

    /// Снимок в рамке: горы и солнце.
    private static let picture = UIGraphicsImageRenderer(size: CGSize(width: 21, height: 21)).image { _ in
        let frame = UIBezierPath(roundedRect: CGRect(x: 1.2, y: 1.2, width: 18.6, height: 18.6), cornerRadius: 4.6)
        frame.lineWidth = 1.6
        frame.stroke()
        frame.addClip()
        UIBezierPath(ovalIn: CGRect(x: 12.6, y: 4.6, width: 3.6, height: 3.6)).fill()
        let hills = UIBezierPath()
        hills.move(to: CGPoint(x: 0, y: 14.4))
        hills.addLine(to: CGPoint(x: 6.6, y: 8.6))
        hills.addLine(to: CGPoint(x: 18, y: 20.6))
        hills.move(to: CGPoint(x: 11.6, y: 13.8))
        hills.addLine(to: CGPoint(x: 14.8, y: 11.2))
        hills.addLine(to: CGPoint(x: 21, y: 16.6))
        hills.lineWidth = 1.6
        hills.lineJoinStyle = .round
        hills.stroke()
    }.withRenderingMode(.alwaysTemplate)
}

private final class HeadRow: UITableViewCell {
    let word = UILabel()

    override init(style: UITableViewCell.CellStyle, reuseIdentifier: String?) {
        super.init(style: style, reuseIdentifier: reuseIdentifier)
        backgroundColor = .clear
        selectionStyle = .none
        word.font = .systemFont(ofSize: 14)
        word.textColor = UIColor(rgb: 0x8D8E93)
        contentView.addSubview(word)
        accessibilityTraits = .header
    }

    required init?(coder: NSCoder) { nil }

    override func layoutSubviews() {
        super.layoutSubviews()
        word.put(32, bounds.height - 23.5, bounds.width - 64, 17)
    }
}

private final class PaperRow: PlateRow {
    private(set) var paper: Paper?
    private let icon = UIImageView(), name = UILabel(), about = UILabel()
    private let tick = Tick(24, isCheck: true)
    /// Отмечают несколько — слева встаёт кружок.
    private var isMarking = false

    override init(style: UITableViewCell.CellStyle, reuseIdentifier: String?) {
        super.init(style: style, reuseIdentifier: reuseIdentifier)
        left = 65
        name.font = .systemFont(ofSize: 17, weight: .semibold)
        name.textColor = .white
        name.lineBreakMode = .byTruncatingMiddle
        about.font = .systemFont(ofSize: 15)
        about.textColor = UIColor(rgb: 0x98989E)
        tick.isUserInteractionEnabled = false
        tick.alpha = 0
        for part in [icon, name, about, tick] { plate.addSubview(part) }
        accessibilityTraits = .button
    }

    required init?(coder: NSCoder) { nil }

    func show(_ paper: Paper, _ look: UIImage) {
        self.paper = paper
        icon.image = look
        name.text = paper.name
        about.text = paper.about
        isAccessibilityElement = true
        accessibilityLabel = paper.name
        accessibilityValue = paper.about
    }

    func mark(_ isOn: Bool, isMarking: Bool, animated: Bool) {
        tick.set(isOn ? 1 : 0, animated: animated)
        tick.alpha = isMarking ? 1 : 0
        accessibilityTraits = isOn ? [.button, .selected] : .button
        guard isMarking != self.isMarking else { return }
        self.isMarking = isMarking
        left = isMarking ? 105 : 65
        setNeedsLayout()
        if animated { layoutIfNeeded() }
    }

    override func layoutSubviews() {
        super.layoutSubviews()
        let shift = isMarking ? 40.0 : 0, wide = plate.bounds.width - 65 - shift - 16
        icon.put(12 + shift, 10, PaperIcon.side, PaperIcon.side)
        name.put(65 + shift, 11.5, wide, 20.5)
        about.put(65 + shift, 34, wide, 18)
        tick.put(shift - 36, (bounds.height - 44) / 2, 44, 44)
    }
}
