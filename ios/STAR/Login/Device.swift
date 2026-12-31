import UIKit

enum Device {
    /// «iPhone 18 Pro Max»: по этому имени человек узнаёт свой телефон в списке входов бота. Обычным путём система
    /// его не говорит, поэтому спрашиваем библиотеку, где оно лежит; не нашлась — просто «iPhone».
    static let name: String = {
        typealias Ask = @convention(c) (CFString) -> Unmanaged<CFTypeRef>?
        guard let library = dlopen("/usr/lib/libMobileGestalt.dylib", RTLD_LAZY),
              let symbol = dlsym(library, "MGCopyAnswer"),
              let name = unsafeBitCast(symbol, to: Ask.self)("marketing-name" as CFString)?.takeRetainedValue() as? String,
              !name.isEmpty else { return UIDevice.current.model }
        return name
    }()
}
