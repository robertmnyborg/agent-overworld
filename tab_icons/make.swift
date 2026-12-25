import AppKit
let dir = CommandLine.arguments[1]
let claude = NSImage(contentsOfFile: dir + "/claude.svg")!
func draw(_ name: String, _ body: () -> Void) {
  let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: 96, pixelsHigh: 96, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
  NSGraphicsContext.saveGraphicsState(); NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep); body(); NSGraphicsContext.restoreGraphicsState()
  try! rep.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: "\(dir)/\(name).png"))
}
func emoji(_ e: String, _ r: NSRect) {
  let s = NSAttributedString(string: e, attributes: [.font: NSFont(name: "AppleColorEmoji", size: r.width * 0.8)!]); let b = s.size()
  s.draw(at: NSPoint(x: r.midX - b.width / 2, y: r.midY - b.height / 2))
}
let full = NSRect(x: 0, y: 0, width: 96, height: 96), badge = NSRect(x: 40, y: 0, width: 56, height: 56)
let roles: [(String, String?)] = [("claude", nil), ("spinoff", "🧵"), ("done", "✅")]
let states: [(String, String?)] = [("", nil), ("-working", "🔄"), ("-blocked", "🚨")]
for (r, re) in roles { for (s, se) in states { draw(r + s) {
  if let re { emoji(re, full) } else { claude.draw(in: full.insetBy(dx: 4, dy: 4)) }
  if let se {
    NSGraphicsContext.current!.compositingOperation = .clear; NSBezierPath(ovalIn: badge.insetBy(dx: -4, dy: -4)).fill()
    NSGraphicsContext.current!.compositingOperation = .sourceOver; emoji(se, badge)
  }
} } }
