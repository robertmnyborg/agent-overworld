import UIKit
import WebKit
// cmux's BrowserPage, reduced: never-adjusted web view, full screen, content inset for its top bar (117) and bottom row (90).
let env = ProcessInfo.processInfo.environment
let TOP = 117.0, BOTTOM = 90.0, SIZE = CGSize(width: 393, height: 852)
final class Safe: UIView { override var safeAreaInsets: UIEdgeInsets { UIEdgeInsets(top: TOP, left: 0, bottom: 34, right: 0) } }
final class Web: WKWebView { override var safeAreaInsets: UIEdgeInsets { UIEdgeInsets(top: TOP, left: 0, bottom: 34, right: 0) } }
final class VC: UIViewController {
  var web: WKWebView!
  override func viewDidLoad() {
    super.viewDidLoad()
    view.backgroundColor = .white
    let box = Safe(frame: CGRect(origin: .zero, size: SIZE)); view.addSubview(box)
    web = Web(frame: box.bounds, configuration: WKWebViewConfiguration())
    web.customUserAgent = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Mobile/15E148"
    web.scrollView.contentInsetAdjustmentBehavior = .never
    web.scrollView.contentInset = UIEdgeInsets(top: TOP, left: 0, bottom: BOTTOM, right: 0)
    web.scrollView.contentOffset.y = -TOP
    box.addSubview(web)
    for r in [CGRect(x: 0, y: 0, width: 393, height: TOP), CGRect(x: 34, y: 852 - 34 - 48, width: 325, height: 48), CGRect(x: 337, y: 852 - 90 - 12 - 44, width: 44, height: 44)] {
      let b = UIView(frame: r); b.backgroundColor = UIColor.systemPink.withAlphaComponent(0.35); b.isUserInteractionEnabled = false; box.addSubview(b) }
    web.load(URLRequest(url: URL(string: env["URL"]!)!))
    Task { @MainActor in
      let steps = try! JSONSerialization.jsonObject(with: Data(contentsOf: URL(fileURLWithPath: env["STEPS"]!))) as! [[String: Any]]
      for (i, s) in steps.enumerated() {
        try? await Task.sleep(nanoseconds: UInt64((s["wait"] as? Double ?? 1) * 1e9))
        var out = ""
        if let y = s["offset"] as? Double { web.scrollView.contentOffset.y = y; try? await Task.sleep(nanoseconds: 300_000_000) }
        if let js = s["js"] as? String { do { out = "\(try await web.callAsyncJavaScript(js, contentWorld: .page) ?? "nil")" } catch { out = "ERR \(error)" } }
        try? await Task.sleep(nanoseconds: UInt64((s["settle"] as? Double ?? 0.6) * 1e9))
        let sc = web.scrollView
        print("\(i) \(s["name"] ?? "") offset=\(sc.contentOffset.y) size=\(sc.contentSize.height) | \(out)")
        if let n = s["name"] as? String { let img = UIGraphicsImageRenderer(size: SIZE).image { _ in box.drawHierarchy(in: box.bounds, afterScreenUpdates: true) }
          try! img.pngData()!.write(to: URL(fileURLWithPath: env["OUT"]! + "/" + n + ".png")) }
      }
      exit(0)
    }
  }
}
final class Scene: UIResponder, UIWindowSceneDelegate { var window: UIWindow?
  func scene(_ s: UIScene, willConnectTo: UISceneSession, options: UIScene.ConnectionOptions) { let w = UIWindow(windowScene: s as! UIWindowScene); w.rootViewController = VC(); w.makeKeyAndVisible(); window = w } }
final class App: UIResponder, UIApplicationDelegate {
  func application(_ a: UIApplication, configurationForConnecting s: UISceneSession, options: UIScene.ConnectionOptions) -> UISceneConfiguration { let c = UISceneConfiguration(name: nil, sessionRole: s.role); c.delegateClass = Scene.self; return c } }
setbuf(stdout, nil)
UIApplicationMain(CommandLine.argc, CommandLine.unsafeArgv, nil, NSStringFromClass(App.self))
