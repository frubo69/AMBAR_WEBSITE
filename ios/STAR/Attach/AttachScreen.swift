import AVFoundation
import Photos
import PhotosUI
import UIKit
import UniformTypeIdentifiers
import VisionKit

/// Шторка со скрепки: камера, медиатека, файлы. Вырастает из скрепки и в неё же уходит.
@available(iOS 18.4, *)
final class AttachScreen: UIViewController {
    /// Ответ ровно один: что послать. Закрыли — пусто, но набранное отдаём и тогда.
    var onDone: (Parcel) -> Void = { _ in }

    private let clip: Clip
    /// Нет — камера занята звонком.
    private let lens: (any Lens)?
    private let shelf: Shelf
    private var basket = Basket()
    private var album = Shelf.Album.empty
    private var access: Shelf.Access
    /// Следим за медиатекой, только когда нас в неё пустили: сама просьба следить уже задаёт человеку вопрос.
    private var isWatching = false

    private enum Tab: Int { case gallery, files, audio }
    private var shown = Tab.gallery
    /// Снимки открыты с вкладки «Файл»: уходят файлами, как есть.
    private var isPaper = false
    private var pages: [Tab: PaperPage] = [:]
    /// Открытая страница файлов; нет — на экране снимки.
    private var page: PaperPage? { isPaper ? nil : pages[shown] }
    /// Всё, что бывает под шапкой.
    private var sides: [UIView] { [hall] + Array(pages.values) }
    /// Что сейчас листают.
    private var sheet: UIScrollView { page?.list ?? grid }

    private let dim = UIView(), card = UIView(), inner = UIView(), pane = UIView()
    /// Снимки или то, что вместо них, пока доступа нет.
    private let hall = UIView()
    private let layout = AttachLayout()
    private(set) lazy var grid = UICollectionView(frame: .zero, collectionViewLayout: layout)
    private lazy var head = AttachTop(onClose: { [weak self] in self?.back() }, onMore: { [weak self] in self?.widen() }, onFind: { [weak self] in self?.seek(true) })
    private let tabs = AttachTabs([("Галерея", "photo.fill.on.rectangle.fill"), ("Файл", "doc.fill"), ("Аудио", "play.circle.fill")])
    private let note = NoteField(.card), send = SendKey()
    /// Стекло внизу одно: вкладки уходят — оно сжимается в строку подписи.
    private let bar = Glass.pane()
    private var isChosen = false
    private lazy var finder = SeekField { [weak self] in self?.seek(false) }
    private let blank = BlankShelf()

    private var berth = Berth(size: CGSize(width: 1, height: 1), safe: .zero)
    /// Верхний край шторки.
    private var edge = 0.0
    private var grip: Grip?
    /// Шторка едет — сетка под пальцем стоит.
    private var pin: Double?
    private var keyboard = 0.0
    private var isOpen = false, isLeaving = false
    private var sending: Task<Void, Never>?
    private var photo: PhotoView?
    private var camera: CameraView?
    private var preheated: Range<Int> = 0..<0
    private lazy var seal = Seal(ink: clip.ink, scale: traitCollection.displayScale)

    private struct Grip {
        var last = 0.0
        var isInList: Bool
        var hasMoved = false
    }

    init(_ clip: Clip, lens: (any Lens)?, shelf: Shelf) {
        self.clip = clip
        self.lens = lens
        self.shelf = shelf
        access = shelf.access
        super.init(nibName: nil, bundle: nil)
        modalPresentationStyle = .overFullScreen
        note.words = clip.text
    }

    required init?(coder: NSCoder) { nil }

    override var preferredStatusBarStyle: UIStatusBarStyle { .lightContent }

    // MARK: - сборка

    override func viewDidLoad() {
        super.viewDidLoad()
        dim.backgroundColor = .black
        dim.alpha = 0
        dim.addGestureRecognizer(UITapGestureRecognizer(target: self, action: #selector(tappedAway)))
        dim.isAccessibilityElement = true
        dim.accessibilityLabel = "Закрыть"
        dim.accessibilityTraits = .button

        // Верхние углы и нижние скруглены по-разному: верх — как у листа, низ — как у экрана.
        let low: CACornerMask = [.layerMinXMaxYCorner, .layerMaxXMaxYCorner], high: CACornerMask = [.layerMinXMinYCorner, .layerMaxXMinYCorner]
        for (view, corners) in [(card, low), (inner, high)] {
            view.clipsToBounds = true
            view.layer.cornerCurve = .continuous
            view.layer.maskedCorners = corners
        }
        inner.backgroundColor = Glass.sheet
        pane.layer.anchorPoint = .zero

        // Непрозрачный: под ним стоит страница, которая его сменит.
        hall.backgroundColor = Glass.sheet
        grid.backgroundColor = .clear
        grid.dataSource = self
        grid.delegate = self
        grid.prefetchDataSource = nil
        grid.contentInsetAdjustmentBehavior = .never
        grid.contentInset.top = AttachTop.height
        grid.showsVerticalScrollIndicator = false
        grid.alwaysBounceVertical = true
        grid.keyboardDismissMode = .interactive
        grid.register(PhotoCell.self, forCellWithReuseIdentifier: "photo")
        grid.register(CameraCell.self, forCellWithReuseIdentifier: "camera")

        tabs.onTap = { [weak self] in self?.chose($0) }
        note.onGrow = { [weak self] in self?.regrow() }
        note.onFocus = { [weak self] in if $0 { self?.settle(at: self?.berth.full ?? 0, speed: 0) } }
        send.addAction(UIAction { [weak self] _ in self?.sendChosen() }, for: .touchUpInside)
        head.tally.addAction(UIAction { [weak self] _ in self?.showChosen() }, for: .touchUpInside)
        blank.onOpen = { UIApplication.shared.open(URL(string: UIApplication.openSettingsURLString)!) }
        blank.onPick = { [weak self] in self?.pickOutside() }
        blank.isHidden = true
        finder.onChange = { [weak self] in self?.page?.query = $0 }
        for part in [note, send, finder] { part.alpha = 0 }
        lean()

        view.addSubview(dim)
        view.addSubview(card)
        card.addSubview(inner)
        inner.addSubview(pane)
        for part in [grid, blank] { hall.addSubview(part) }
        for part in [hall, head, bar, tabs, note, send, finder] { pane.addSubview(part) }

        let pull = UIPanGestureRecognizer(target: self, action: #selector(pulled))
        pull.delegate = self
        card.addGestureRecognizer(pull)
        NotificationCenter.default.addObserver(self, selector: #selector(keyboardMoves), name: UIResponder.keyboardWillChangeFrameNotification, object: nil)
        card.isHidden = true                                // до первого кадра движения её нет
        load(shelf.recent)
        if access != .unknown { reload() }
        lens?.onLast = { CameraCell.last = $0 }
        lens?.onSight = { [weak self] sight in
            self?.camera?.show(sight)
            self?.showLive(sight != nil)
        }
        clip.papers.onChange = { [weak self] in self?.showPapers() }
    }

    isolated deinit { if isWatching { shelf.source.watch(self, false) } }

    /// Место на экране уже известно, а первый кадр ещё не показан: подниматься пора сейчас.
    override func viewIsAppearing(_ animated: Bool) {
        super.viewIsAppearing(animated)
        rise()
    }

    override func viewDidLayoutSubviews() {
        super.viewDidLayoutSubviews()
        fit()
    }

    private func fit() {
        let new = Berth(size: view.bounds.size, safe: view.safeAreaInsets)
        guard new != berth else { return }
        let isFull = isOpen && edge == berth.full
        berth = new
        dim.frame = view.bounds
        photo?.frame = view.bounds
        camera?.frame = view.bounds
        pane.bounds = CGRect(x: 0, y: 0, width: new.size.width, height: new.size.height - new.full)
        for part in sides + [grid, blank] { part.frame = pane.bounds }
        head.put(0, 0, new.size.width, AttachTop.height)
        foot()
        if !isLeaving { place(isFull ? new.full : new.half) }
    }

    /// Сколько снизу занято: последнее должно вставать над вкладками, а при поиске — над клавиатурой.
    private func foot() {
        let low = AttachTabs.height + 26 + max(0, view.safeAreaInsets.bottom - 14)
        grid.contentInset.bottom = low
        for page in pages.values { page.list.contentInset.bottom = max(low, keyboard > 0 ? keyboard + SeekField.height + 24 : 0) }
    }

    /// Поставить шторку верхним краем на эту высоту.
    private func place(_ top: Double) {
        edge = top
        let frame = berth.frame(top)
        card.frame = frame
        inner.frame = card.bounds
        let scale = frame.width / max(1, berth.size.width)
        pane.layer.position = .zero
        pane.transform = CGAffineTransform(scaleX: scale, y: scale)
        inner.layer.cornerRadius = berth.topRound
        card.layer.cornerRadius = berth.lowRound(top)
        dock(frame.height / scale)
    }

    /// Низ шторки: панель вкладок или подпись с кнопкой. Стоит у нижнего края того, что видно.
    private func dock(_ height: Double) {
        let width = berth.size.width, isTyping = keyboard > 0
        let low = isTyping ? height - keyboard - 8 : height - 18 - (edge <= berth.full + 1 ? max(0, view.safeAreaInsets.bottom - 18) * 0.35 : 0)
        let side = isTyping ? 16.0 : 28
        let wide = CGRect(x: 17, y: low - AttachTabs.height, width: width - 34, height: AttachTabs.height)
        let line = CGRect(x: side, y: low - (isTyping ? 0 : 6) - note.height, width: width - side * 2, height: note.height)
        tabs.seat(wide)
        bar.frame = isChosen ? line : wide
        note.seat(line)
        send.seat(CGRect(x: line.maxX - 43, y: line.maxY - 37, width: 40, height: 34))
        finder.put(16, low - SeekField.height - 9, width - 32, SeekField.height)
    }

    /// Вид низа: вкладки — или подпись с кнопкой, которые выезжают из-под них.
    private func lean() {
        let drop = AttachTabs.height - 41
        tabs.transform = isChosen ? CGAffineTransform(scaleX: 0.85, y: 0.85) : .identity
        note.transform = isChosen ? .identity : CGAffineTransform(translationX: 6, y: drop)
        send.transform = isChosen ? .identity : CGAffineTransform(translationX: 0, y: drop).scaledBy(x: 0.01, y: 0.01)
        send.fly(isChosen)
        Glass.round(bar, most: isChosen ? 20 : nil)
    }

    /// Скрепка — в точках этого экрана.
    private func spot() -> CGRect? { clip.spot().map { view.convert($0, from: nil) } }

    private func regrow() {
        photo?.setNeedsLayout()
        UIView.animate(withDuration: 0.2) { self.dock(self.card.bounds.height / max(0.01, self.pane.transform.a)) }
    }

    // MARK: - вырасти и уйти

    private func rise() {
        guard !isOpen else { return }
        fit()                                               // раскладка самого экрана будет только к следующему кадру
        view.layoutIfNeeded()
        isOpen = true
        card.isHidden = false
        clip.feel(.light)
        let to = card.frame, width = berth.size.width
        let from = spot() ?? CGRect(x: to.midX - 22, y: berth.size.height, width: 45, height: 45)
        grow(from: from, to: to, x: Morph.openX, y: Morph.openY, width: Morph.openWidth, height: Morph.openHeight, of: width)
        for (number, ride) in clip.rides().enumerated() { card.layer.add(ride, forKey: "ride\(number)") }
        turn(Morph.round(open: from.size, to: to.size), top: berth.topRound, low: berth.lowRound(edge))
        // Сначала это стекло кнопки, потом сквозь него проступает содержимое.
        inner.layer.play("backgroundColor", [clip.fill.cgColor, Self.haze, Self.haze, Glass.sheet.cgColor], times: [0, 0.1, 0.4, 1], for: 11 * Morph.step)
        card.layer.play("opacity", [1, 0.8, 0.95, 1], for: 0.1)
        pane.layer.play("opacity", Morph.openShow, for: Double(Morph.openShow.count - 1) * Morph.step)
        seal(from: from.size, to: to.size, width: Morph.openWidth, height: Morph.openHeight)
        seal.melt()
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.1) { [seal] in seal.layer.removeFromSuperlayer() }
        UIView.animate(withDuration: 0.29, delay: 0, options: .curveLinear) { self.dim.alpha = Self.dark }
        clip.show(false) {}
        lens?.start()
        if access == .unknown { Task { await self.ask() } }
        UIAccessibility.post(notification: .screenChanged, argument: head.title)
    }

    /// Знак держится середины шторки и растёт вместе с ней.
    private func seal(from: CGSize, to: CGSize, width: Spring, height: Spring) {
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        inner.layer.addSublayer(seal.layer)
        seal.layer.position = CGPoint(x: to.width / 2, y: to.height / 2)
        seal.layer.setAffineTransform(CGAffineTransform(scaleX: to.width / Seal.side, y: to.width / Seal.side))
        seal.layer.add(width.move("position.x", from.width / 2, to.width / 2), forKey: "x")
        seal.layer.add(height.move("position.y", from.height / 2, to.height / 2), forKey: "y")
        seal.layer.add(width.move("transform.scale", from.width / Seal.side, to.width / Seal.side), forKey: "s")
        CATransaction.commit()
    }

    private static let dark = 0.262
    private static let haze = UIColor(rgb: 0x48484C).cgColor

    /// Рамка едет четырьмя пружинами; содержимое растёт вместе с шириной.
    private func grow(from: CGRect, to: CGRect, x: Spring, y: Spring, width: Spring, height: Spring, of whole: Double) {
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        card.layer.add(x.move("position.x", from.midX, to.midX), forKey: "x")
        card.layer.add(y.move("position.y", from.midY, to.midY), forKey: "y")
        for layer in [card.layer, inner.layer] {
            layer.add(width.move("bounds.size.width", from.width, to.width), forKey: "w")
            layer.add(height.move("bounds.size.height", from.height, to.height), forKey: "h")
        }
        inner.layer.add(width.move("position.x", from.width / 2, to.width / 2), forKey: "x")
        inner.layer.add(height.move("position.y", from.height / 2, to.height / 2), forKey: "y")
        pane.layer.add(width.move("transform.scale", from.width / whole, to.width / whole), forKey: "s")
        CATransaction.commit()
    }

    private func turn(_ round: [Double], top: Double, low: Double) {
        let time = Double(round.count) * Morph.step
        inner.layer.play("cornerRadius", round + [top], for: time)
        card.layer.play("cornerRadius", round + [low], for: time)
    }

    @objc private func tappedAway() { close() }

    /// Уйти, ничего не отправив.
    func close() {
        guard !isLeaving else { return }
        sending?.cancel()
        let words = note.words
        basket.items.forEach { $0.forget() }
        // Странице говорим сразу: поле и скрепка нужны ей к концу движения, а не после него.
        onDone(Parcel(text: words))
        leave {}
    }

    private func leave(_ then: @escaping () -> Void) {
        guard !isLeaving else { return }
        isLeaving = true
        view.isUserInteractionEnabled = false
        view.endEditing(true)
        lens?.stop()
        shelf.releaseAll()
        shelf.warm()
        clip.feel(.light)
        for layer in [card.layer, inner.layer, pane.layer] { layer.freeze() }
        let from = card.frame, width = berth.size.width
        guard let to = spot() else { return slide(then) }
        CATransaction.begin()
        CATransaction.setDisableActions(true)
        card.frame = to
        inner.frame = card.bounds
        pane.transform = CGAffineTransform(scaleX: to.width / width, y: to.width / width)
        CATransaction.commit()
        grow(from: from, to: to, x: Morph.shutX, y: Morph.shutY, width: Morph.shutWidth, height: Morph.shutHeight, of: width)
        turn(Morph.round(shut: from.size, to: to.size), top: to.width / 2, low: to.width / 2)
        inner.layer.cornerRadius = to.width / 2
        card.layer.cornerRadius = to.width / 2
        pane.layer.opacity = 0
        pane.layer.play("opacity", Morph.shutShow, for: Double(Morph.shutShow.count - 1) * Morph.step)
        inner.backgroundColor = clip.fill
        inner.layer.play("backgroundColor", [Glass.sheet.cgColor, Self.haze, Self.haze, clip.fill.cgColor], times: [0, 0.35, 0.65, 1], for: 0.27)
        seal(from: from.size, to: to.size, width: Morph.shutWidth, height: Morph.shutHeight)
        seal.settle()
        UIView.animate(withDuration: 0.2, delay: 0, options: .curveEaseIn) { self.dim.alpha = 0 }
        // Настоящая скрепка встаёт под нашей, когда та уже на ней стоит, а наша гаснет, когда настоящая нарисована: подмены
        // не видно, даже если странице в этот миг не до скрепки.
        DispatchQueue.main.asyncAfter(deadline: .now() + 0.27) { [self] in
            let still = CACurrentMediaTime() + 0.1
            clip.show(true) { [self] in
                UIView.animate(withDuration: 0.08, delay: max(0, still - CACurrentMediaTime()), options: .curveEaseOut) { self.card.alpha = 0 } completion: { _ in
                    self.presentingViewController?.dismiss(animated: false)     // вместе с тем, что открыто поверх
                    then()
                }
            }
        }
    }

    /// Скрепки на экране уже нет — уезжаем вниз.
    private func slide(_ then: @escaping () -> Void) {
        clip.show(true) {}
        UIView.animate(withDuration: 0.28, delay: 0, options: .curveEaseIn) {
            self.card.frame.origin.y = self.berth.size.height
            self.dim.alpha = 0
        } completion: { _ in
            self.presentingViewController?.dismiss(animated: false)
            then()
        }
    }

    // MARK: - тянуть

    @objc private func pulled(_ pan: UIPanGestureRecognizer) {
        let shift = pan.translation(in: view).y
        switch pan.state {
        case .began:
            if let now = card.layer.presentation(), card.layer.animationKeys() != nil {
                // Поймали на ходу: дальше едем от того места, где её видно.
                for layer in [card.layer, inner.layer, pane.layer] { layer.removeAllAnimations() }
                place(now.frame.minY)
            }
            grip = Grip(last: shift, isInList: pane.bounds.contains(pan.location(in: pane)) && pan.location(in: pane).y > AttachTop.height)
        case .changed:
            guard var grip else { return }
            let step = shift - grip.last
            grip.last = shift
            let isAtTop = sheet.contentOffset.y <= -sheet.contentInset.top + 0.5
            if !grip.isInList || (step < 0 ? edge > berth.full : isAtTop) {
                grip.hasMoved = true
                pin = sheet.contentOffset.y
                place(max(berth.full, edge + step))
                if keyboard > 0, step > 2 { view.endEditing(true) }
            } else if step != 0 { pin = nil }
            self.grip = grip
        case .ended, .cancelled, .failed:
            guard let grip else { return }
            self.grip = nil
            if grip.hasMoved { settle(pan.velocity(in: view).y) }
            DispatchQueue.main.async { self.pin = nil }
        default: break
        }
    }

    private func settle(_ speed: Double) {
        let aim = edge + speed * 0.12
        if aim > berth.half + berth.height * 0.22, speed > -200 { return close() }
        settle(at: aim < (berth.full + berth.half) / 2 ? berth.full : berth.half, speed: speed)
    }

    private func settle(at goal: Double, speed: Double) {
        guard isOpen, !isLeaving, abs(goal - edge) > 0.5 else { return }
        UIView.animate(springDuration: 0.38, bounce: 0.06, initialSpringVelocity: speed / (goal - edge), options: [.allowUserInteraction, .beginFromCurrentState]) {
            self.place(goal)
        }
    }

    @objc private func keyboardMoves(_ word: Notification) {
        guard let info = word.userInfo, let end = (info[UIResponder.keyboardFrameEndUserInfoKey] as? NSValue)?.cgRectValue, let window = view.window else { return }
        let edge = view.convert(window.convert(end, from: window.screen.coordinateSpace), from: window).minY
        let cover = end.isEmpty ? 0 : max(0, view.bounds.maxY - edge)
        let new = cover > view.safeAreaInsets.bottom + 8 ? cover : 0
        guard new != keyboard else { return }
        keyboard = new
        let time = info[UIResponder.keyboardAnimationDurationUserInfoKey] as? Double ?? 0.25
        let curve = info[UIResponder.keyboardAnimationCurveUserInfoKey] as? UInt ?? 7
        UIView.animate(withDuration: time, delay: 0, options: [.init(rawValue: curve << 16), .beginFromCurrentState, .allowUserInteraction]) {
            self.photo?.keyboard = new
            self.foot()
            if !self.isLeaving { self.dock(self.card.bounds.height / max(0.01, self.pane.transform.a)) }
        }
    }

    // MARK: - медиатека

    private func ask() async {
        await shelf.source.ask()
        reload()
    }

    /// Что зависит от доступа: следить ли за медиатекой, «+» рядом с названием, кнопки вместо фото. Альбом тут не подсказка:
    /// не пустили — он пуст, как и был.
    private func admit() {
        access = shelf.access
        if !isWatching, shelf.isOpen {
            isWatching = true
            shelf.source.watch(self, true)
        }
        head.more.isHidden = access != .some
        head.title.isEnabled = shelf.isOpen
        blank.isHidden = access != .none
    }

    /// Перечитать открытый альбом: ищем не на главном потоке, движение шторки этого не ждёт.
    private func reload(keep: Bool = false) {
        admit()
        let place = album.place, name = album.name
        Task {
            let fresh = if let place, album.name != Shelf.Album.empty.name { await Shelf.album(place, name) } else { await shelf.source.recents() }
            guard album.place == place, !isLeaving else { return }
            if fresh.name == Shelf.Album.empty.name { shelf.keep(fresh) }
            guard !fresh.looks(like: album) else { return }
            let spot = grid.contentOffset
            load(fresh)
            guard keep else { return }
            grid.layoutIfNeeded()
            if spot.y > -grid.contentInset.top { grid.contentOffset = spot }
            chosenChanged()
        }
    }

    private func load(_ album: Shelf.Album) {
        admit()
        self.album = album
        head.name(album.name)
        preheated = 0..<0
        grid.reloadData()
        grid.contentOffset.y = -grid.contentInset.top
        head.title.menu = UIMenu(children: [UIDeferredMenuElement.uncached { [weak self] done in
            Task { done(await self?.albums() ?? []) }
        }])
    }

    private func albums() async -> [UIMenuElement] {
        let all = await [shelf.source.recents()] + Shelf.others()
        return all.map { album in
            UIAction(title: album.name, subtitle: "\(album.count)", state: album.place == self.album.place ? .on : .off) { [weak self] _ in
                self?.clip.feel(.selection)
                self?.shelf.releaseAll()
                self?.load(album)
            }
        }
    }

    /// Открыта часть фото — показать системный выбор, какие ещё открыть.
    private func widen() { PHPhotoLibrary.shared().presentLimitedLibraryPicker(from: self) }

    private var side: Double { layout.side * traitCollection.displayScale }

    /// Соседние ряды готовим заранее — прокрутка не показывает серых клеток.
    private func preheat() {
        guard album.count > 0, layout.side > 0 else { return }
        let seen = grid.indexPathsForVisibleItems.map { $0.item - 1 }.filter { $0 >= 0 }
        guard let low = seen.min(), let high = seen.max() else { return }
        let want = max(0, low - 12)..<min(album.count, high + 25)
        guard abs(want.lowerBound - preheated.lowerBound) > 8 || abs(want.upperBound - preheated.upperBound) > 8 else { return }
        shelf.release(preheated.filter { !want.contains($0) && $0 < album.count }.map { album[$0] }, side: side)
        shelf.prepare(want.filter { !preheated.contains($0) }.map { album[$0] }, side: side)
        preheated = want
    }

    // MARK: - выбор

    private func toggle(_ item: Item) {
        hold()
        guard basket.toggle(item) else {
            clip.feel(.error)
            return send.shake()
        }
        clip.feel(.selection)
        chosenChanged()
    }

    private func chosenChanged() {
        for case let cell as PhotoCell in grid.visibleCells {
            guard let asset = cell.asset else { continue }
            cell.tick.set(basket.order(asset.localIdentifier), animated: true)
            if let look = basket.known(asset)?.look { cell.picture.image = look }
        }
        photo?.refresh()
        picked(basket.items.count)
    }

    /// Выбрано столько-то: вместо вкладок — подпись и «Отправить».
    private func picked(_ count: Int) {
        head.tally.count(count)
        let has = count > 0
        guard has != isChosen else { return }
        isChosen = has
        if !has { view.endEditing(true) }
        tabs.isUserInteractionEnabled = !has
        // Встречные превращения система перемножает, и сжатое до точки на миг раздулось бы в разы: прежнее обрываем.
        for part in [tabs, note, send] as [UIView] { part.layer.freeze() }
        // Ход и времена — телеграма: стекло переливается 0,4 с, вкладки гаснут сразу, подпись проступает дольше.
        let move = UIViewPropertyAnimator(duration: 0.4, controlPoint1: CGPoint(x: 0.38, y: 0.7), controlPoint2: CGPoint(x: 0.125, y: 1)) {
            self.dock(self.card.bounds.height / max(0.01, self.pane.transform.a))
            self.lean()
            self.crown()
        }
        move.startAnimation()
        for (part, time, alpha) in [(tabs, has ? 0.1 : 0.25, has ? 0.0 : 1), (note, 0.25, has ? 1 : 0), (send, 0.2, has ? 1 : 0)] as [(UIView, Double, Double)] {
            UIView.animate(withDuration: time, delay: 0, options: [.curveEaseInOut, .beginFromCurrentState, .allowUserInteraction]) { part.alpha = alpha }
        }
    }

    /// Нажали на число выбранных — смотрят только их.
    private func showChosen() {
        guard page == nil, let first = basket.items.first else { return }
        clip.feel(.light)
        view.endEditing(true)
        let cell = spotted(first).flatMap { grid.cellForItem(at: IndexPath(item: $0 + 1, section: 0)) as? PhotoCell }
        open(.chosen(basket.items), at: 0, from: cell.map { ($0.convert($0.bounds, to: view), $0.picture.image) })
        cell?.picture.isHidden = true
    }

    private func spotted(_ item: Item) -> Int? { item.asset.flatMap { album.index(of: $0) } }

    // MARK: - вкладки

    /// Второй раз на ту же вкладку — наверх и во весь рост, как в телеграме.
    private func chose(_ index: Int) {
        guard let new = Tab(rawValue: index), isOpen, !isLeaving else { return }
        clip.feel(.selection)
        guard new != shown || isPaper else {
            sheet.setContentOffset(CGPoint(x: 0, y: -sheet.contentInset.top), animated: true)
            return settle(at: berth.full, speed: 0)
        }
        turn(new)
    }

    /// Прежнее содержимое тает над новым, а карточка чуть приседает. Времена — телеграма.
    private func turn(_ new: Tab, isPaper: Bool = false) {
        if isPaper != self.isPaper {
            basket.items.forEach { $0.forget() }
            basket = Basket(isPaper: isPaper)
            chosenChanged()
        }
        (shown, self.isPaper) = (new, isPaper)
        let next: UIView = new == .gallery || isPaper ? hall : paper(new)
        let others = sides.filter { $0 !== next }
        // Ещё тает с прошлого раза — проступает обратно, где была.
        let isBack = !next.isHidden
        if !isBack {
            next.alpha = 1
            next.isHidden = false
            pane.insertSubview(next, at: 0)
        }
        if next === hall { lens?.start() }
        tabs.choose(new.rawValue, animated: true)
        UIView.animate(withDuration: 0.23, delay: 0, options: [.curveEaseInOut, .allowUserInteraction, .beginFromCurrentState]) {
            next.alpha = 1
            if !isBack { others.forEach { $0.alpha = 0 } }
            self.crown()
        } completion: { [weak self] _ in
            guard let self, (page ?? hall) === next else { return }
            others.forEach { $0.isHidden = true }
            if next !== hall, photo == nil, camera == nil { lens?.stop() }
        }
        nod()
    }

    /// Шапка — по тому, что открыто.
    private func crown() {
        head.turn(page?.title, isBack: isPaper, canFind: page.map { $0.canSeek && $0.query == nil && $0.marked.isEmpty } ?? false)
        head.tally.isUserInteractionEnabled = page == nil
        head.isOver = sheet.contentOffset.y > -sheet.contentInset.top + 1
    }

    /// Карточка уходит на десять точек вниз и возвращается пружиной. Вкладки стоят.
    private func nod() {
        let back = Spring(speed: 44, calm: 0.52), scale = max(0.01, pane.transform.a)
        for (layer, depth) in [(card.layer, 10.0), (tabs.layer, -10 / scale), (bar.layer, -10 / scale)] {
            let now = layer.animation(forKey: "nod") == nil ? 0 : (layer.presentation()?.position.y ?? layer.position.y) - layer.position.y
            let down = CABasicAnimation(keyPath: "position.y"), up = back.move("position.y", depth, 0), both = CAAnimationGroup()
            (down.fromValue, down.toValue, down.duration, down.timingFunction) = (now, depth, 0.2, CAMediaTimingFunction(name: .default))
            for part in [down, up] { part.isAdditive = true }
            up.beginTime = 0.2
            both.animations = [down, up]
            both.duration = 0.2 + up.duration
            both.preferredFrameRateRange = .fast
            layer.add(both, forKey: "nod")
        }
    }

    private func paper(_ tab: Tab) -> PaperPage {
        if let page = pages[tab] { return page }
        let page = tab == .audio ? PaperPage("Аудио", [.files], header: "Ваши чаты", isMusic: true)
            : PaperPage("Файл", PaperPage.Way.allCases.filter { $0 != .scan || Scan.isPossible }, header: "Недавно отправленные")
        page.frame = pane.bounds
        page.scroller = self
        page.onWay = { [weak self] in self?.go($0) }
        page.onSend = { [weak self] in self?.deliver(Parcel(again: [$0.id], isBare: true)) }
        page.onMark = { [weak self] in self?.marked($0) }
        page.isHidden = true
        pages[tab] = page
        showPapers()
        foot()
        return page
    }

    private func showPapers() {
        pages[.files]?.show(clip.papers.sent)
        pages[.audio]?.show(clip.papers.music)
        if let page, page.canSeek, head.find.alpha == 0, page.query == nil { UIView.animate(withDuration: 0.2) { self.crown() } }
    }

    private func marked(_ count: Int?) {
        guard let count else {
            clip.feel(.error)
            return send.shake()
        }
        clip.feel(.selection)
        picked(count)
    }

    private func go(_ way: PaperPage.Way) {
        clip.feel(.light)
        switch way {
        case .photos: turn(shown, isPaper: true)
        case .files:
            let picker = UIDocumentPickerViewController(forOpeningContentTypes: shown == .audio ? [.audio] : [.item], asCopy: true)
            picker.allowsMultipleSelection = true
            picker.delegate = self
            present(picker, animated: true)
        case .scan:
            guard lens != nil else { return AVAccess.busy(over: self) }
            let scan = Scan { [weak self] file in
                file.map { self?.deliver(Parcel(files: [$0], isPaper: true, isBare: true)) }
            }
            scan.open(over: self)
        }
    }

    /// Крестик: из снимков, открытых с вкладки «Файл», — на шаг назад, к ней.
    private func back() { isPaper ? turn(shown) : close() }

    private func seek(_ isOn: Bool) {
        guard let page, (page.query != nil) != isOn else { return }
        clip.feel(.light)
        finder.text.text = ""
        finder.hint(shown == .audio ? "Поиск" : "Поиск по отправленным файлам")
        page.query = isOn ? "" : nil
        page.list.contentOffset.y = -page.list.contentInset.top
        if isOn { finder.text.becomeFirstResponder() } else { view.endEditing(true) }
        tabs.isUserInteractionEnabled = !isOn
        if isOn { settle(at: berth.full, speed: 0) }
        UIView.animate(springDuration: 0.4, bounce: 0, options: [.beginFromCurrentState, .allowUserInteraction]) {
            self.finder.alpha = isOn ? 1 : 0
            for part in [self.tabs, self.bar] { part.alpha = isOn ? 0 : 1 }
            self.crown()
        }
    }

    /// Доступа к фото нет — остаётся системная медиатека: ей разрешение не нужно.
    private func pickOutside() {
        var wish = PHPickerConfiguration()
        wish.filter = .any(of: [.images, .videos])
        wish.selectionLimit = Basket.limit
        wish.selection = .ordered
        wish.preferredAssetRepresentationMode = .current
        let picker = PHPickerViewController(configuration: wish)
        picker.delegate = self
        present(picker, animated: true)
    }

    // MARK: - отправка

    private func sendChosen() {
        if let page { deliver(Parcel(again: page.marked)) } else { send(basket.items) }
    }

    /// Файлы готовились, пока человек выбирал. Не успели — кнопка крутится, а крестик отменяет.
    func send(_ items: [Item]) {
        guard sending == nil, !isLeaving, !items.isEmpty else { return }
        items.forEach { $0.prepare() }
        sending = Task {
            let wheel = Task {
                try await Task.sleep(for: .seconds(0.15))
                if sending != nil { spin(true) }
            }
            var files: [URL] = []
            for item in items { if let file = await item.file() { files.append(file) } }
            guard !Task.isCancelled else { return }
            wheel.cancel()
            sending = nil
            spin(false)
            guard files.count == items.count else { return missing() }
            deliver(Parcel(files: files, isPaper: isPaper))
        }
    }

    private func spin(_ isOn: Bool) {
        send.isBusy = isOn
        photo?.send.isBusy = isOn
    }

    /// Пока готовилось, человек вернулся к выбору или взялся править — отправка отменяется.
    private func hold() {
        sending?.cancel()
        sending = nil
        spin(false)
    }

    private func missing() {
        clip.feel(.error)
        let box = UIAlertController(title: "Телефон не отдал выбранное", message: "Снимок может лежать в iCloud. Проверьте интернет.", preferredStyle: .alert)
        box.addAction(UIAlertAction(title: "OK", style: .default))
        present(box, animated: true)
    }

    private func deliver(_ parcel: Parcel) {
        guard !isLeaving else { return }
        var parcel = parcel
        parcel.text = note.words
        onDone(parcel)
        let cover: UIView? = photo ?? camera
        photo?.isUserInteractionEnabled = false
        UIView.animate(withDuration: 0.18, delay: 0, options: .curveEaseOut) { cover?.alpha = 0 }
        leave {}
    }

    // MARK: - камера и просмотр

    private func showLive(_ isLive: Bool) {
        guard let lens, camera == nil, let cell = grid.cellForItem(at: IndexPath(item: 0, section: 0)) as? CameraCell else { return }
        cell.host(lens.view)
        guard isLive != (lens.view.alpha > 0.5) else { return }
        UIView.animate(withDuration: isLive ? 0.25 : 0) { lens.view.alpha = isLive ? 1 : 0 }
    }

    private func openCamera() {
        guard let cell = grid.cellForItem(at: IndexPath(item: 0, section: 0)) as? CameraCell else { return }
        guard let lens else { return AVAccess.busy(over: self) }
        if lens.sight == nil, AVAccess.isClosed { return AVAccess.explain(over: self) }
        clip.feel(.light)
        view.endEditing(true)
        let camera = CameraView(lens: lens, feel: clip.feel)
        camera.frame = view.bounds
        camera.safe = view.safeAreaInsets
        camera.onClose = { [weak self] in self?.closeCamera() }
        camera.onShot = { [weak self] file, isFilm in self?.show(shot: file, isFilm: isFilm) }
        view.addSubview(camera)
        self.camera = camera
        camera.open(from: cell.convert(cell.bounds, to: view))
        camera.show(lens.sight)
    }

    private func closeCamera() {
        guard let camera, let lens else { return }
        reveal(0)
        let cell = grid.cellForItem(at: IndexPath(item: 0, section: 0)) as? CameraCell
        camera.close(to: cell.map { $0.convert($0.bounds, to: view) }) { [weak self] in
            self?.camera = nil
            cell?.host(lens.view)
            camera.removeFromSuperview()
        }
    }

    private func show(shot: URL, isFilm: Bool) {
        let item = Item(shot: shot, isFilm: isFilm, isPaper: isPaper)
        Task {
            let look = isFilm ? await Develop.frame(shot) : await Develop.open(shot, side: Develop.screen)
            guard let camera, !isLeaving, let look else { return }
            item.poster = UIImage(cgImage: look)
            open(.shot(item), at: 0, from: (camera.stage.frame, item.poster))
        }
    }

    private func openPhoto(_ index: Int, _ cell: PhotoCell) {
        clip.feel(.light)
        view.endEditing(true)
        open(.album, at: index, from: (cell.convert(cell.bounds, to: view), cell.picture.image))
        cell.picture.isHidden = true
    }

    /// Что листают в просмотре: альбом с нужного места, выбранное из него или только что снятое.
    private enum Show { case album, chosen([Item]), shot(Item) }

    private func open(_ what: Show, at index: Int, from: (CGRect, UIImage?)?) {
        guard photo == nil else { return }
        let album = album
        let shots: [Item]?, shot: Item?
        switch what {
        case .album: (shots, shot) = (nil, nil)
        case .chosen(let items): (shots, shot) = (items, nil)
        case .shot(let item): (shots, shot) = ([item], item)
        }
        let feed = PhotoView.Feed(
            count: shots?.count ?? album.count,
            item: { [basket] in shots?[$0] ?? basket.item(album[$0]) },
            order: { [basket] in basket.order($0.id) },
            toggle: { [weak self] in self?.toggle($0) },
            chosen: { [basket] in basket.items.isEmpty ? 0 : basket.items.count + (shot == nil ? 0 : 1) },
            isLone: shot != nil)
        let photo = PhotoView(feed, shelf: shelf, words: note.words, feel: clip.feel)
        photo.frame = view.bounds
        photo.safe = view.safeAreaInsets
        photo.place = { [weak self] index in
            guard let self else { return nil }
            if shot != nil { return camera?.stage.frame }
            return (shots.map { spotted($0[index]) } ?? index).flatMap { self.spot(of: $0) }
        }
        photo.onTouch = { [weak self] in self?.hold() }
        photo.onEdit = { [weak self] in self?.chosenChanged() }
        photo.onSend = { [weak self] item, words in
            guard let self else { return }
            note.words = words
            // Снятое уходит вместе с тем, что уже выбрано.
            send(basket.items + (shot != nil || basket.items.isEmpty ? [item] : []))
        }
        photo.onGone = { [weak self] words in
            self?.note.words = words
            self?.photo?.removeFromSuperview()
            self?.photo = nil
        }
        photo.onAway = { [weak self] in
            for case let cell as PhotoCell in self?.grid.visibleCells ?? [] { cell.picture.isHidden = false }
        }
        view.addSubview(photo)
        self.photo = photo
        photo.open(at: index, from: from)
    }

    /// Клетка снимка на экране: туда он вернётся. Её могли прокрутить — подвинем сетку.
    private func spot(of index: Int) -> CGRect? {
        reveal(index + 1)
        guard let cell = grid.cellForItem(at: IndexPath(item: index + 1, section: 0)) as? PhotoCell else { return nil }
        for case let other as PhotoCell in grid.visibleCells { other.picture.isHidden = other === cell }
        return cell.convert(cell.bounds, to: view)
    }

    private func reveal(_ item: Int) {
        let frame = layout.frame(item), seen = card.bounds.height / max(0.01, pane.transform.a)
        let low = grid.contentOffset.y + AttachTop.height, high = grid.contentOffset.y + seen - AttachTabs.height - 26
        guard frame.minY < low - 1 || frame.maxY > high + 1 else { return }
        let most = max(-grid.contentInset.top, grid.contentSize.height + grid.contentInset.bottom - grid.bounds.height)
        grid.contentOffset.y = min(most, max(-grid.contentInset.top, frame.midY - (AttachTop.height + seen - AttachTabs.height) / 2))
        grid.layoutIfNeeded()
    }
}

// MARK: - сетка

@available(iOS 18.4, *)
extension AttachScreen: UICollectionViewDataSource, UICollectionViewDelegate, UIGestureRecognizerDelegate {
    func collectionView(_ grid: UICollectionView, numberOfItemsInSection section: Int) -> Int { album.count + 1 }

    func collectionView(_ grid: UICollectionView, cellForItemAt path: IndexPath) -> UICollectionViewCell {
        guard path.item > 0 else {
            let cell = grid.dequeueReusableCell(withReuseIdentifier: "camera", for: path) as! CameraCell
            if let lens, camera == nil {
                cell.host(lens.view)
                if lens.sight == nil { lens.view.alpha = 0 }
            }
            return cell
        }
        let cell = grid.dequeueReusableCell(withReuseIdentifier: "photo", for: path) as! PhotoCell
        let asset = album[path.item - 1]
        cell.show(asset, from: shelf, side: side, edited: basket.known(asset)?.look, order: basket.order(asset.localIdentifier))
        cell.onTick = { [weak self, weak cell] in
            guard let self, let cell, let path = self.grid.indexPath(for: cell) else { return }
            toggle(basket.item(album[path.item - 1]))
        }
        return cell
    }

    func collectionView(_ grid: UICollectionView, didSelectItemAt path: IndexPath) {
        guard path.item > 0 else { return openCamera() }
        guard let cell = grid.cellForItem(at: path) as? PhotoCell else { return }
        openPhoto(path.item - 1, cell)
    }

    func scrollViewDidScroll(_ scroll: UIScrollView) {
        guard scroll === sheet else { return }
        let rest = -scroll.contentInset.top
        if let pin, scroll.contentOffset.y != pin { scroll.contentOffset.y = pin }
        else if scroll.contentOffset.y < rest { scroll.contentOffset.y = rest }     // тянут вниз — едет шторка, а не список
        head.isOver = scroll.contentOffset.y > rest + 1
        if scroll === grid { preheat() }
    }

    func scrollViewWillEndDragging(_ scroll: UIScrollView, withVelocity velocity: CGPoint, targetContentOffset: UnsafeMutablePointer<CGPoint>) {
        if let pin { targetContentOffset.pointee.y = pin }
    }

    func gestureRecognizer(_ one: UIGestureRecognizer, shouldRecognizeSimultaneouslyWith other: UIGestureRecognizer) -> Bool { other === sheet.panGestureRecognizer }

    func gestureRecognizerShouldBegin(_ gesture: UIGestureRecognizer) -> Bool {
        guard let pan = gesture as? UIPanGestureRecognizer else { return true }
        let speed = pan.velocity(in: view)
        return isOpen && !isLeaving && abs(speed.y) > abs(speed.x)
    }
}

@available(iOS 18.4, *)
extension AttachScreen: PHPhotoLibraryChangeObserver {
    nonisolated func photoLibraryDidChange(_ change: PHChange) {
        Task { @MainActor in
            guard isOpen, !isLeaving, photo == nil, camera == nil, change.changeDetails(for: album.found) != nil || shelf.access != access else { return }
            reload(keep: true)
        }
    }
}

@available(iOS 18.4, *)
extension AttachScreen: UIDocumentPickerDelegate, PHPickerViewControllerDelegate {
    func documentPicker(_ picker: UIDocumentPickerViewController, didPickDocumentsAt files: [URL]) {
        guard !files.isEmpty, !isLeaving else { return }
        // Копии система кладёт в свою папку и не убирает: переносим к остальным.
        let own = files.map { file in
            let place = Documents.place(file.lastPathComponent)
            return (try? FileManager.default.moveItem(at: file, to: place)) == nil ? file : place
        }
        deliver(Parcel(files: own, isPaper: true, isBare: true))
    }

    func picker(_ picker: PHPickerViewController, didFinishPicking results: [PHPickerResult]) {
        picker.dismiss(animated: true)
        guard !results.isEmpty, sending == nil else { return }
        sending = Task {
            let files = await PhoneGallery.take(results.map(\.itemProvider), asIs: isPaper)
            sending = nil
            guard !Task.isCancelled else { return }
            files.count == results.count ? deliver(Parcel(files: files, isPaper: isPaper)) : missing()
        }
    }
}

/// Где шторка стоит: до середины и во весь рост.
struct Berth: Equatable {
    let size: CGSize, safe: UIEdgeInsets

    /// До середины — ровно столько, чтобы было видно четыре ряда; на маленьком экране — сколько поместится.
    var height: Double { min(size.width * 1.4557, (size.height - safe.top) * 0.72).rounded() }
    var half: Double { size.height - 5 - height }
    var full: Double { safe.top + 6 }
    /// До середины — поля по пять точек, во весь рост их нет.
    func inset(_ top: Double) -> Double { 5 * min(1, max(0, (top - full) / max(1, half - full))) }

    func frame(_ top: Double) -> CGRect {
        let inset = inset(top)
        return CGRect(x: inset, y: top, width: size.width - inset * 2, height: top > half ? height : size.height - top - inset)
    }

    let topRound = 37.0
    /// Низ повторяет углы экрана. Радиус телефон не говорит, но его выдаёт высота чёлки.
    func lowRound(_ top: Double) -> Double {
        let screen: Double = switch safe.top {
        case 61...: 62
        case 58...: 55
        case 46...: 47
        case 40...: 41
        default: 0
        }
        return screen == 0 ? 14 * inset(top) / 5 : screen - inset(top)
    }
}

/// Доступа к фото нет: открыть его или выбрать через систему.
final class BlankShelf: UIView {
    var onOpen: () -> Void = {}, onPick: () -> Void = {}
    private let open = key("Открыть доступ", Glass.blue), pick = key("Выбрать фото", UIColor(rgb: 0x2C2C2E))

    init() {
        super.init(frame: .zero)
        open.addAction(UIAction { [weak self] _ in self?.onOpen() }, for: .touchUpInside)
        pick.addAction(UIAction { [weak self] _ in self?.onPick() }, for: .touchUpInside)
        addSubview(open)
        addSubview(pick)
    }

    required init?(coder: NSCoder) { nil }

    override func layoutSubviews() {
        super.layoutSubviews()
        let side = AttachLayout.side(in: bounds.width), left = side + 20, wide = bounds.width - left - 20
        open.put(left, AttachTop.height + side - 6 - 48, wide, 48)
        pick.put(left, AttachTop.height + side + 6, wide, 48)
    }

    private static func key(_ title: String, _ color: UIColor) -> UIButton {
        var look = UIButton.Configuration.filled()
        look.baseBackgroundColor = color
        look.baseForegroundColor = .white
        look.cornerStyle = .capsule
        look.attributedTitle = AttributedString(title, attributes: AttributeContainer([.font: UIFont.systemFont(ofSize: 17, weight: .semibold)]))
        return UIButton(configuration: look)
    }

    /// Клетка камеры — под этим же видом.
    override func point(inside point: CGPoint, with event: UIEvent?) -> Bool { open.frame.contains(point) || pick.frame.contains(point) }
}

/// Камера закрыта в настройках телефона — говорим, где открыть.
enum AVAccess {
    /// Человек сам закрыл нам камеру.
    static var isClosed: Bool { [.denied, .restricted].contains(AVCaptureDevice.authorizationStatus(for: .video)) }

    static func busy(over screen: UIViewController) {
        let box = UIAlertController(title: "Камера занята звонком", message: nil, preferredStyle: .alert)
        box.addAction(UIAlertAction(title: "OK", style: .default))
        screen.present(box, animated: true)
    }

    static func explain(over screen: UIViewController) {
        let box = UIAlertController(title: "Нет доступа к камере", message: nil, preferredStyle: .alert)
        box.addAction(UIAlertAction(title: "Отмена", style: .cancel))
        box.addAction(UIAlertAction(title: "Настройки", style: .default) { _ in UIApplication.shared.open(URL(string: UIApplication.openSettingsURLString)!) })
        screen.present(box, animated: true)
    }
}
