import AVFoundation
import UIKit

/// Сканер кодов, который страница просит у телеграма (`showScanQrPopup`). Нашёл — говорит и ждёт следующего: закрывает
/// его страница или человек.
final class ScannerScreen: UIViewController, AVCaptureMetadataOutputObjectsDelegate {
    private let found: (String?) -> Void
    private let session = AVCaptureSession()
    private var picture: AVCaptureVideoPreviewLayer?
    private var last = ""
    private var isDone = false

    init(title: String, found: @escaping (String?) -> Void) {
        self.found = found
        super.init(nibName: nil, bundle: nil)
        self.title = title
        modalPresentationStyle = .fullScreen
    }

    required init?(coder: NSCoder) { nil }

    override var preferredStatusBarStyle: UIStatusBarStyle { .lightContent }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = Look.backdrop
        if let camera = AVCaptureDevice.default(for: .video), let input = try? AVCaptureDeviceInput(device: camera), session.canAddInput(input) {
            session.addInput(input)
            let output = AVCaptureMetadataOutput()
            if session.canAddOutput(output) {
                session.addOutput(output)
                output.setMetadataObjectsDelegate(self, queue: .main)
                let wanted: [AVMetadataObject.ObjectType] = [.qr, .ean13, .ean8, .code128, .code39, .upce, .dataMatrix, .pdf417]
                output.metadataObjectTypes = wanted.filter(output.availableMetadataObjectTypes.contains)
            }
        }
        let picture = AVCaptureVideoPreviewLayer(session: session)
        picture.videoGravity = .resizeAspectFill
        view.layer.addSublayer(picture)
        self.picture = picture

        let words = UILabel()
        words.text = title
        words.font = Look.font(20, .semibold)
        words.textColor = Look.text
        words.textAlignment = .center
        words.numberOfLines = 0
        let close = SolidButton("Закрыть", icon: "xmark", gold: false)
        close.addAction(UIAction { [weak self] _ in self?.finish() }, for: .touchUpInside)
        for part in [words, close] {
            part.translatesAutoresizingMaskIntoConstraints = false
            view.addSubview(part)
        }
        NSLayoutConstraint.activate([
            words.topAnchor.constraint(equalTo: view.safeAreaLayoutGuide.topAnchor, constant: 20),
            words.leadingAnchor.constraint(equalTo: view.leadingAnchor, constant: 24),
            words.trailingAnchor.constraint(equalTo: view.trailingAnchor, constant: -24),
            close.leadingAnchor.constraint(equalTo: view.leadingAnchor, constant: 24),
            close.trailingAnchor.constraint(equalTo: view.trailingAnchor, constant: -24),
            close.bottomAnchor.constraint(equalTo: view.safeAreaLayoutGuide.bottomAnchor, constant: -16),
        ])
    }

    override func viewDidLayoutSubviews() {
        super.viewDidLayoutSubviews()
        picture?.frame = view.bounds
    }

    override func viewWillAppear(_ animated: Bool) {
        super.viewWillAppear(animated)
        run(true)
    }

    override func viewDidDisappear(_ animated: Bool) {
        super.viewDidDisappear(animated)
        run(false)
    }

    /// Камера включается с заметной задержкой: на главном потоке экран бы замер.
    private func run(_ on: Bool) {
        nonisolated(unsafe) let session = session
        DispatchQueue.global(qos: .userInitiated).async { on ? session.startRunning() : session.stopRunning() }
    }

    func finish() {
        guard !isDone else { return }
        isDone = true
        found(nil)
        dismiss(animated: true)
    }

    nonisolated func metadataOutput(_ output: AVCaptureMetadataOutput, didOutput objects: [AVMetadataObject], from connection: AVCaptureConnection) {
        let text = objects.lazy.compactMap { ($0 as? AVMetadataMachineReadableCodeObject)?.stringValue }.first
        MainActor.assumeIsolated {
            guard let text, text != last, !isDone else { return }
            last = text
            found(text)
        }
    }
}
