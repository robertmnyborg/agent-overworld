// swift tab_icons/make.swift tab_icons: draws the PNGs from claude.svg, agy.svg and the system emojis.
//   models/<model>.png, marks/<mark>.png   plain pictures, for the phone page and the left rail
//   tabs/<model>[-spinoff|-done][+working|+blocked].png   tab icons: each shows the one thing to read first
import AppKit
let dir = CommandLine.arguments[1]
let full = NSRect(x: 0, y: 0, width: 96, height: 96)
for d in ["models", "marks", "tabs"] { try! FileManager.default.createDirectory(atPath: "\(dir)/\(d)", withIntermediateDirectories: true) }
func draw(_ name: String, tag: Int? = nil, _ body: () -> Void) {
  let rep = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: 96, pixelsHigh: 96, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
  NSGraphicsContext.saveGraphicsState(); NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep); body(); NSGraphicsContext.restoreGraphicsState()
  // One invisible pixel, in a place of its own, tells icons that look the same apart: the tab remembers its model and kind (tab_roles.py).
  if let tag { rep.setColor(NSColor(deviceRed: 1, green: 0, blue: 0, alpha: 2.0 / 255), atX: tag, y: 0) }
  try! rep.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: "\(dir)/\(name).png"))
}
let emoji = ["spinoff": "🧵", "done": "✅", "working": "🔄", "blocked": "🚨"]
func paint(_ what: String) {
  guard let e = emoji[what] else { return NSImage(contentsOfFile: "\(dir)/\(what).svg")!.draw(in: full.insetBy(dx: 4, dy: 4)) }
  let s = NSAttributedString(string: e, attributes: [.font: NSFont(name: "AppleColorEmoji", size: 77)!]); let b = s.size()
  s.draw(at: NSPoint(x: full.midX - b.width / 2, y: full.midY - b.height / 2))
}
for mark in emoji.keys { draw("marks/" + mark) { paint(mark) } }
var tag = 0
for model in ["claude", "agy"] {
  draw("models/" + model) { paint(model) }
  for role in ["", "-spinoff", "-done"] {
    for state in ["", "+working", "+blocked"] {
      draw("tabs/" + model + role + state, tag: tag) { paint(!state.isEmpty ? String(state.dropFirst()) : !role.isEmpty ? String(role.dropFirst()) : model) }
      tag += 1
    }
  }
}
