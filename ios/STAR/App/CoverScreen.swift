import UIKit

/// Знак на фоне — точь-в-точь экран запуска: пока страница готовится, глаз не видит смены экранов.
final class CoverScreen: UIViewController {
    let mark = UIImageView(image: Look.mark)

    override var preferredStatusBarStyle: UIStatusBarStyle { .lightContent }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = Look.backdrop
        mark.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(mark)
        NSLayoutConstraint.activate([
            mark.centerXAnchor.constraint(equalTo: view.centerXAnchor),
            mark.centerYAnchor.constraint(equalTo: view.centerYAnchor),
        ])
    }
}
