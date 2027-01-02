import AVFoundation
import Photos
import UIKit

/// Просмотр: снимок на весь экран, подпись, правка, отправка. Вырастает из клетки и в неё же возвращается.
@available(iOS 18.4, *)
final class PhotoView: UIView {
    struct Feed {
        let count: Int
        let item: (Int) -> Item
        let order: (Item) -> Int
        let toggle: (Item) -> Void
        /// Сколько выбрано всего.
        let chosen: () -> Int
        /// Только что снятое: листать и выбирать не из чего.
        let isLone: Bool
    }

    var safe = UIEdgeInsets.zero
    var keyboard = 0.0 {
        didSet {
            guard keyboard != oldValue else { return }
            setNeedsLayout()
            layoutIfNeeded()
        }
    }
    /// Клетка снимка в точках этого вида: туда он и вернётся.
    var place: (Int) -> CGRect? = { _ in nil }
    var onEdit: () -> Void = {}
    /// Взялись за снимок: отправка, если уже идёт, должна остановиться.
    var onTouch: () -> Void = {}
    var onSend: (Item, String) -> Void = { _, _ in }
    /// Снимок сел в клетку — её картинку пора показать.
    var onAway: () -> Void = {}
    var onGone: (String) -> Void = { _ in }
    let send = SendKey()

    private let feed: Feed, shelf: Shelf, feel: (Feel) -> Void
    private let back = UIView(), veil = UIView(), shade = Shade()
    private let flow = UICollectionViewFlowLayout()
    private lazy var pages = UICollectionView(frame: .zero, collectionViewLayout: flow)
    private let tick = Tick(32.6), note = NoteField(.photo), tools = Glass.pane()
    private lazy var leaveKey = Glass.key("chevron.left", 20, .medium, label: "Назад") { [weak self] in self?.close() }
    private lazy var writtenKey = Glass.key("checkmark", 18, .semibold, label: "Готово") { [weak self] in _ = self?.note.text.resignFirstResponder() }
    private var keys: [UIButton] = []
    private var index = 0
    private var isBare = false, isLeaving = false
    /// Насколько снимок утащили пальцем.
    private var shift = 0.0
    private var editor: Editor?
    private var wait: Task<Void, Never>?
    private static let space = 20.0

    init(_ feed: Feed, shelf: Shelf, words: String, feel: @escaping (Feel) -> Void) {
        self.feed = feed
        self.shelf = shelf
        self.feel = feel
        super.init(frame: .zero)
        back.backgroundColor = .black
        veil.backgroundColor = UIColor(white: 0, alpha: 0.5)
        veil.alpha = 0
        veil.isUserInteractionEnabled = false
        flow.scrollDirection = .horizontal
        flow.minimumLineSpacing = 0
        pages.isPagingEnabled = true
        pages.backgroundColor = .clear
        pages.showsHorizontalScrollIndicator = false
        pages.contentInsetAdjustmentBehavior = .never
        pages.hideEdges()
        pages.dataSource = self
        pages.delegate = self
        pages.register(PageCell.self, forCellWithReuseIdentifier: "page")
        note.words = words
        note.onGrow = { [weak self] in
            self?.setNeedsLayout()
            UIView.animate(withDuration: 0.2) { self?.layoutIfNeeded() }
        }
        tick.addAction(UIAction { [weak self] _ in self?.tapTick() }, for: .touchUpInside)
        tick.isHidden = feed.isLone
        send.addAction(UIAction { [weak self] _ in self?.tapSend() }, for: .touchUpInside)
        let acts: [(UIImage?, String, (PhotoView) -> () -> Void)] = [
            (Glyph.symbol("crop", 20), "Обрезать", { me in { me.edit { CropView($0, $1, $2) } } }),
            (Glyph.symbol("pencil.tip.crop.circle", 22), "Рисовать", { me in { me.edit { DrawView($0, $1, $2) } } }),
            (Glyph.sliders, "Свет и цвет", { me in { me.edit { TuneView($0, $1, $2) } } }),
            (Glyph.hd(false), "Высокое качество", { me in { me.toggleHD() } }),
        ]
        keys = acts.map { image, label, act in
            let key = UIButton(type: .custom, primaryAction: UIAction { [weak self] _ in if let self { act(self)() } })
            key.setImage(image, for: .normal)
            key.tintColor = .white
            key.accessibilityLabel = label
            tools.contentView.addSubview(key)
            return key
        }
        writtenKey.alpha = 0
        for part in [back, pages, shade, veil, tick, leaveKey, tools, send, note, writtenKey] as [UIView] { addSubview(part) }

        let tap = UITapGestureRecognizer(target: self, action: #selector(tapped)), twice = UITapGestureRecognizer(target: self, action: #selector(tappedTwice))
        twice.numberOfTapsRequired = 2
        tap.require(toFail: twice)
        let pan = UIPanGestureRecognizer(target: self, action: #selector(panned))
        pan.delegate = self
        for gesture in [tap, twice, pan] { pages.addGestureRecognizer(gesture) }
        pages.panGestureRecognizer.require(toFail: pan)
        accessibilityViewIsModal = true
    }

    required init?(coder: NSCoder) { nil }

    private var chrome: [UIView] { [shade, tick, leaveKey, tools, send, note] }
    private var current: Item { feed.item(index) }
    private var page: PageCell? { pages.cellForItem(at: IndexPath(item: index, section: 0)) as? PageCell }

    override func layoutSubviews() {
        super.layoutSubviews()
        let width = bounds.width, height = bounds.height
        back.frame = bounds
        veil.frame = bounds
        editor?.frame = bounds
        if pages.bounds.size.height != height {
            pages.frame = CGRect(x: -Self.space / 2, y: 0, width: width + Self.space, height: height)
            flow.itemSize = pages.bounds.size
            pages.contentOffset.x = Double(index) * pages.bounds.width
        }
        let isNotched = safe.top > 30
        shade.put(0, 0, width, safe.top + 44)
        tick.put(width - 33 - 24, safe.top + (isNotched ? 6 : 20) - 24, 48, 48)
        let low = height - max(12, safe.bottom - 8.7), line = 43.4
        leaveKey.put(25.7, low - line, 44.6, line)
        send.put(width - 25.7 - 46.6, low - line, 46.6, line)
        let wide = min(206.6, width - 25.7 * 2 - 91.2 - 24)
        tools.put((width - wide) / 2, low - line, wide, line)
        let step = (wide - 44.6) / 3
        for (at, key) in keys.enumerated() { key.put(22.3 + step * Double(at) - 24, 0, 48, line) }
        let isWriting = keyboard > 0
        let foot = isWriting ? height - keyboard - 8 : low - line - 17
        note.put(15.6, foot - note.height, width - 31.2 - (isWriting ? 52 : 0), note.height)
        writtenKey.put(width - 15.6 - 44, foot - 41.5, 44, 44)
        dress()
    }

    /// Что видно поверх снимка — по тому, что сейчас происходит. Подпись держится, пока снимок не отпустили.
    private func dress() {
        let all = editor != nil || isBare || isLeaving ? 0.0 : 1, held = all * max(0, 1 - abs(shift) / 75), isWriting = keyboard > 0
        note.alpha = all
        shade.alpha = held
        for part in [leaveKey, tools, send, tick] as [UIView] { part.alpha = isWriting ? 0 : held }
        for part in [writtenKey, veil] as [UIView] { part.alpha = isWriting ? all : 0 }
    }

    // MARK: - вырасти и вернуться

    func open(at index: Int, from: (CGRect, UIImage?)?) {
        self.index = index
        layoutIfNeeded()
        pages.reloadData()
        pages.contentOffset.x = Double(index) * pages.bounds.width
        pages.layoutIfNeeded()
        refresh()
        warm()
        back.alpha = 0
        chrome.forEach { $0.alpha = 0 }
        UIView.animate(withDuration: 0.11, delay: 0, options: .curveLinear) { self.back.alpha = 1 }
        UIView.animate(withDuration: 0.06, delay: 0.04, options: [.curveLinear, .allowUserInteraction]) { self.dress() }
        UIAccessibility.post(notification: .screenChanged, argument: leaveKey)
        guard let page, let (cell, image) = from else { return }
        if page.picture.image == nil { page.picture.image = image }
        page.isVeiled = true
        fly(page.picture.image ?? image, from: cell, to: page.convert(page.shown, to: self), for: 0.18, bounce: 0.1) { page.isVeiled = false }
    }

    func close() {
        guard !isLeaving, editor == nil else { return }
        onTouch()
        cool()
        isLeaving = true
        isUserInteractionEnabled = false
        endEditing(true)
        let words = note.words
        let page = page
        let from = page.map { $0.convert($0.shown, to: self) }
        UIView.animate(withDuration: 0.08) {
            self.back.alpha = 0
            self.dress()
        }
        let gone = { [onAway, onGone] in
            onAway()
            onGone(words)
        }
        guard let page, let from, let to = place(index) else {
            UIView.animate(withDuration: 0.18) {
                self.pages.alpha = 0
                self.pages.transform = self.pages.transform.scaledBy(x: 0.9, y: 0.9)
            } completion: { _ in gone() }
            return
        }
        page.stop()
        page.isVeiled = true
        let bird = fly(page.picture.image, from: from, to: to, for: 0.185, gone)
        // Снятое ложится на живую картинку камеры: растворяется в ней, а не подменяется.
        if feed.isLone { UIView.animate(withDuration: 0.12, delay: 0.1) { bird.alpha = 0 } }
    }

    /// Снимок летит сам: рамка меняет размер, а картинка внутри всегда её заполняет.
    @discardableResult private func fly(_ image: UIImage?, from: CGRect, to: CGRect, for time: Double, bounce: Double = 0, _ done: @escaping () -> Void) -> UIView {
        let bird = UIImageView(image: image)
        bird.contentMode = .scaleAspectFill
        bird.clipsToBounds = true
        bird.frame = from
        insertSubview(bird, aboveSubview: pages)
        UIView.animate(springDuration: time, bounce: bounce) { bird.frame = to } completion: { _ in
            done()
            bird.removeFromSuperview()
        }
        return bird
    }

    // MARK: - касания

    @objc private func tapped(_ tap: UITapGestureRecognizer) {
        if keyboard > 0 { _ = note.text.resignFirstResponder(); return }
        if page?.isFilm == true { page?.toggle(); return }
        isBare.toggle()
        UIView.animate(withDuration: 0.2) { self.dress() }
    }

    @objc private func tappedTwice(_ tap: UITapGestureRecognizer) {
        guard keyboard == 0, let page else { return }
        page.zoomIn(at: tap.location(in: page))
    }

    /// Вниз или вверх — снимок едет за пальцем и возвращается в клетку.
    @objc private func panned(_ pan: UIPanGestureRecognizer) {
        switch pan.state {
        case .began: endEditing(true)
        case .changed:
            shift = pan.translation(in: self).y
            pages.transform = CGAffineTransform(translationX: 0, y: shift)
            back.alpha = max(0, 1 - abs(shift) / 38)
            dress()
        case .ended:
            guard abs(shift + pan.velocity(in: self).y * 0.15) > 90 else { return settle() }
            close()
        case .cancelled, .failed: settle()
        default: break
        }
    }

    private func settle() {
        shift = 0
        UIView.animate(springDuration: 0.3, bounce: 0.1, options: .allowUserInteraction) {
            self.pages.transform = .identity
            self.back.alpha = 1
            self.dress()
        }
    }

    private func tapTick() {
        feed.toggle(current)
        refresh()
    }

    private func tapSend() {
        guard !send.isBusy else { return }
        feel(.light)
        onSend(current, note.words)
    }

    /// Номер, число на кнопке, «HD» — под снимок, который сейчас на экране.
    func refresh() {
        guard feed.count > 0 else { return }
        let item = current
        tick.set(feed.order(item), animated: tick.window != nil)
        keys[3].setImage(Glyph.hd(item.edit.isHD), for: .normal)
        keys[3].accessibilityTraits = item.edit.isHD ? [.button, .selected] : .button
        for (key, isOn) in zip(keys, [!item.edit.crop.isPlain, item.edit.ink != nil, !item.edit.tune.isPlain]) { key.tintColor = isOn ? Glass.yellow : .white }
        tools.isHidden = item.isFilm
        send.count(feed.chosen())
    }

    /// Задержались на снимке — готовим его: нажмут «Отправить», а он уже уменьшен. Ролики долгие, их — только по выбору.
    private func warm() {
        wait?.cancel()
        let item = current
        guard !item.isFilm else { return }
        wait = Task {
            guard (try? await Task.sleep(for: .seconds(0.4))) != nil else { return }
            item.prepare()
        }
    }

    /// Ушли с невыбранного — его файл не нужен.
    private func cool() {
        wait?.cancel()
        if feed.order(current) == 0 { current.forget() }
    }

    // MARK: - правка

    private func toggleHD() {
        onTouch()
        var edit = current.edit
        edit.isHD.toggle()
        current.change(edit, look: current.look)
        warm()
        feel(.selection)
        refresh()
        onEdit()
    }

    private func edit(_ make: @escaping (CGImage, Edit, UIEdgeInsets) -> Editor) {
        guard editor == nil, let page else { return }
        onTouch()
        feel(.light)
        endEditing(true)
        let item = current
        Task { [weak self, item] in
            guard let self, let base = await item.base(shelf), editor == nil, !isLeaving, item.id == current.id else { return }
            page.reset()
            let editor = make(base, item.edit, safe)
            editor.feel = feel
            editor.frame = bounds
            editor.onDone = { [weak self, item] edit in self?.finish(item, base, edit) }
            insertSubview(editor, aboveSubview: pages)      // кнопки просмотра — над правкой: они гаснут и проступают поверх неё
            self.editor = editor
            editor.layoutIfNeeded()
            editor.enter(from: page.convert(page.shown, to: self))
            pages.alpha = 0
            UIView.animate(withDuration: 0.15) { self.dress() }
        }
    }

    private func finish(_ item: Item, _ base: CGImage, _ edit: Edit?) {
        guard let editor else { return }
        Task {
            if let edit, edit != item.edit {
                let look = edit.isInvisible ? nil : await Develop.look(base, edit)
                item.change(edit, look: look.map { UIImage(cgImage: $0) })
                page?.show(item, from: shelf)
                page?.layoutIfNeeded()
                item.prepare()
                onEdit()
            }
            refresh()
            let to = page.map { $0.convert($0.shown, to: self) } ?? bounds
            editor.leave(to: to) {
                self.pages.alpha = 1
                editor.removeFromSuperview()
            }
            self.editor = nil
            UIView.animate(withDuration: 0.2, delay: 0.06, options: .allowUserInteraction) { self.dress() }
        }
    }
}

@available(iOS 18.4, *)
extension PhotoView: UICollectionViewDataSource, UICollectionViewDelegate, UIGestureRecognizerDelegate {
    func collectionView(_ pages: UICollectionView, numberOfItemsInSection section: Int) -> Int { feed.count }

    func collectionView(_ pages: UICollectionView, cellForItemAt path: IndexPath) -> UICollectionViewCell {
        let page = pages.dequeueReusableCell(withReuseIdentifier: "page", for: path) as! PageCell
        page.space = Self.space / 2
        page.show(feed.item(path.item), from: shelf)
        return page
    }

    func collectionView(_ pages: UICollectionView, didEndDisplaying cell: UICollectionViewCell, forItemAt path: IndexPath) {
        (cell as? PageCell)?.reset()
    }

    func scrollViewDidScroll(_ scroll: UIScrollView) {
        guard scroll.isDragging || scroll.isDecelerating, scroll.bounds.width > 0 else { return }
        let at = min(feed.count - 1, max(0, Int((scroll.contentOffset.x / scroll.bounds.width).rounded())))
        guard at != index else { return }
        page?.stop()
        cool()
        index = at
        warm()
        refresh()
    }

    override func gestureRecognizerShouldBegin(_ gesture: UIGestureRecognizer) -> Bool {
        guard let pan = gesture as? UIPanGestureRecognizer, pan.view === pages, pan !== pages.panGestureRecognizer else { return true }
        let speed = pan.velocity(in: self)
        return !(page?.isZoomed ?? false) && abs(speed.y) > abs(speed.x) * 1.2
    }
}

/// Одна страница просмотра: снимок с приближением или ролик.
@available(iOS 18.4, *)
final class PageCell: UICollectionViewCell, UIScrollViewDelegate {
    let picture = UIImageView()
    var space = 0.0
    private(set) var isFilm = false
    private let zoom = UIScrollView(), film = Film(), play = UIImageView()
    private var item: Item?, shelf: Shelf?
    private var request: PHImageRequestID?
    private var ratio = CGSize(width: 3, height: 4)
    private var loading: Task<Void, Never>?
    private var isSharp = false

    override init(frame: CGRect) {
        super.init(frame: frame)
        zoom.delegate = self
        zoom.showsVerticalScrollIndicator = false
        zoom.showsHorizontalScrollIndicator = false
        zoom.contentInsetAdjustmentBehavior = .never
        zoom.hideEdges()
        zoom.decelerationRate = .fast
        zoom.maximumZoomScale = 4
        picture.contentMode = .scaleAspectFill
        picture.clipsToBounds = true
        play.image = UIImage(systemName: "play.fill", withConfiguration: UIImage.SymbolConfiguration(pointSize: 28, weight: .regular))
        play.tintColor = .white
        play.contentMode = .center
        play.backgroundColor = UIColor(white: 0, alpha: 0.45)
        play.layer.cornerRadius = 34
        film.isHidden = true
        contentView.addSubview(zoom)
        zoom.addSubview(picture)
        picture.addSubview(film)
        contentView.addSubview(play)
        film.onEnd = { [weak self] in self?.showPlay(true) }
    }

    required init?(coder: NSCoder) { nil }

    var isVeiled = false {
        didSet {
            zoom.isHidden = isVeiled
            play.isHidden = isVeiled || !isFilm
        }
    }
    var isZoomed: Bool { zoom.zoomScale > 1.01 }

    /// Где сейчас сам снимок, в точках страницы.
    var shown: CGRect { zoom.convert(picture.frame, to: self) }

    override func layoutSubviews() {
        super.layoutSubviews()
        let frame = contentView.bounds.insetBy(dx: space, dy: 0)
        if zoom.frame != frame { zoom.frame = frame }
        if zoom.zoomScale == 1 { fit() }
        play.frame = CGRect(x: frame.midX - 34, y: frame.midY - 34, width: 68, height: 68)
    }

    private func fit() {
        let room = zoom.bounds.size
        guard room.width > 0, ratio.width > 0, ratio.height > 0 else { return }
        let scale = min(room.width / ratio.width, room.height / ratio.height)
        let size = CGSize(width: ratio.width * scale, height: ratio.height * scale)
        picture.frame = CGRect(origin: .zero, size: size)
        film.frame = picture.bounds
        zoom.contentSize = size
        middle()
    }

    private func middle() {
        let room = zoom.bounds.size, size = zoom.contentSize
        zoom.contentInset = UIEdgeInsets(top: max(0, (room.height - size.height) / 2), left: max(0, (room.width - size.width) / 2), bottom: 0, right: 0)
    }

    func show(_ item: Item, from shelf: Shelf) {
        reset()
        self.item = item
        self.shelf = shelf
        isFilm = item.isFilm
        isVeiled = false
        showPlay(true)
        picture.image = item.look ?? item.poster
        ratio = item.look?.size ?? item.size
        setNeedsLayout()
        guard item.look == nil else { return }
        let id = item.id, scale = max(2, traitCollection.displayScale)
        let size = CGSize(width: UIScreen.main.bounds.width * scale, height: UIScreen.main.bounds.height * scale)
        guard let asset = item.asset else { return }
        request = shelf.whole(asset, size: size) { [weak self] image, _ in
            guard let self, self.item?.id == id, item.look == nil else { return }
            picture.image = image
        }
    }

    /// Прокрутили дальше или закрыли: снова во весь экран и без звука.
    func reset() {
        if let request { shelf?.forget(request) }
        request = nil
        isSharp = false
        stop()
        zoom.setZoomScale(1, animated: false)
    }

    func stop() {
        loading?.cancel()
        loading = nil
        guard !film.isHidden else { return }
        film.stop()
        film.isHidden = true
        showPlay(true)
    }

    private func showPlay(_ isOn: Bool) {
        play.isHidden = !isFilm || isVeiled
        UIView.animate(withDuration: 0.15) { self.play.alpha = isOn ? 1 : 0 }
    }

    /// Играть или остановить ролик.
    func toggle() {
        guard let item, isFilm else { return }
        if !film.isHidden {
            film.toggle()
            return showPlay(!film.isPlaying)
        }
        guard loading == nil else { return }
        showPlay(false)
        loading = Task {
            let film = await item.film()
            loading = nil
            guard !Task.isCancelled, let film else { return showPlay(true) }
            self.film.play(film)
            self.film.isHidden = false
        }
    }

    func zoomIn(at point: CGPoint) {
        guard !isFilm else { return }
        if isZoomed { return zoom.setZoomScale(1, animated: true) }
        let spot = convert(point, to: picture)
        guard picture.bounds.contains(spot) else { return }
        let size = CGSize(width: zoom.bounds.width / 2.5, height: zoom.bounds.height / 2.5)
        zoom.zoom(to: CGRect(x: spot.x - size.width / 2, y: spot.y - size.height / 2, width: size.width, height: size.height), animated: true)
    }

    func viewForZooming(in scroll: UIScrollView) -> UIView? { isFilm ? nil : picture }
    func scrollViewDidZoom(_ scroll: UIScrollView) { middle() }

    func scrollViewDidEndZooming(_ scroll: UIScrollView, with view: UIView?, atScale scale: CGFloat) {
        guard scale > 1.4, !isSharp, let item, item.look == nil, let asset = item.asset, let shelf else { return }
        isSharp = true
        let id = item.id
        request = shelf.whole(asset, size: CGSize(width: 3600, height: 3600)) { [weak self] image, isFinal in
            guard let self, isFinal, self.item?.id == id else { return }
            picture.image = image
        }
    }

    /// Ролик поверх своего первого кадра.
    private final class Film: UIView {
        override class var layerClass: AnyClass { AVPlayerLayer.self }
        private var player: AVPlayer?
        private var watch: (any NSObjectProtocol)?
        var onEnd: () -> Void = {}
        var isPlaying: Bool { (player?.rate ?? 0) > 0 }

        func play(_ item: AVPlayerItem) {
            let player = AVPlayer(playerItem: item)
            (layer as? AVPlayerLayer)?.player = player
            (layer as? AVPlayerLayer)?.videoGravity = .resizeAspectFill
            self.player = player
            watch = NotificationCenter.default.addObserver(forName: AVPlayerItem.didPlayToEndTimeNotification, object: item, queue: .main) { [weak self] _ in
                MainActor.assumeIsolated {
                    self?.player?.seek(to: .zero)
                    self?.onEnd()
                }
            }
            player.play()
        }

        func toggle() { isPlaying ? player?.pause() : player?.play() }

        func stop() {
            player?.pause()
            player = nil
            (layer as? AVPlayerLayer)?.player = nil
            if let watch { NotificationCenter.default.removeObserver(watch) }
            watch = nil
        }
    }
}

/// Мягкая тень сверху: часы и кружок видно на любом снимке.
final class Shade: UIView {
    override class var layerClass: AnyClass { CAGradientLayer.self }

    override init(frame: CGRect) {
        super.init(frame: frame)
        isUserInteractionEnabled = false
        let layer = layer as? CAGradientLayer
        layer?.colors = [0.5, 0.36, 0.12, 0].map { UIColor(white: 0, alpha: $0).cgColor }
        layer?.locations = [0, 0.45, 0.8, 1]
    }

    required init?(coder: NSCoder) { nil }
}

/// Значки, которых нет у системы.
enum Glyph {
    static func symbol(_ name: String, _ size: Double, _ weight: UIImage.SymbolWeight = .regular) -> UIImage? {
        UIImage(systemName: name, withConfiguration: UIImage.SymbolConfiguration(pointSize: size, weight: weight))
    }

    /// Два ползунка.
    static let sliders = draw(24) { ink in
        for (line, knob) in [(7.2, 7.4), (16.8, 16.6)] {
            for (from, to) in [(2.0, knob - 3.2), (knob + 3.2, 22.0)] where to > from {
                ink.move(to: CGPoint(x: from, y: line))
                ink.addLine(to: CGPoint(x: to, y: line))
            }
            ink.addEllipse(in: CGRect(x: knob - 3.2, y: line - 3.2, width: 6.4, height: 6.4))
        }
        ink.strokePath()
    }

    /// Включено — залит.
    static func hd(_ isOn: Bool) -> UIImage {
        draw(25) { ink in
            let box = CGPath(roundedRect: CGRect(x: 1, y: 1, width: 23, height: 23), cornerWidth: 7, cornerHeight: 7, transform: nil)
            ink.addPath(box)
            isOn ? ink.fillPath() : ink.strokePath()
            let word = NSAttributedString(string: "HD", attributes: [.font: UIFont.systemFont(ofSize: 11, weight: .bold), .foregroundColor: UIColor.black])
            let size = word.size()
            if isOn { ink.setBlendMode(.destinationOut) }
            word.draw(at: CGPoint(x: (25 - size.width) / 2, y: (25 - size.height) / 2))
        }
    }

    private static func draw(_ side: Double, _ work: (CGContext) -> Void) -> UIImage {
        UIGraphicsImageRenderer(size: CGSize(width: side, height: side)).image { page in
            page.cgContext.setLineWidth(1.8)
            page.cgContext.setLineCap(.round)
            work(page.cgContext)
        }.withRenderingMode(.alwaysTemplate)
    }
}
