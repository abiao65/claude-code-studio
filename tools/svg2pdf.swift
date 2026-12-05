// Draws an SVG into one vector PDF page of the given width and height in points, using the Mac's own WebKit.
// Text and lines stay vector, so the PDF is sharp at any zoom; the page size is the size viewers show it at.
// Used by feature_map_view.py, which compiles it into a temporary folder. Reads only the SVG it is given; WebKit
// keeps nothing (a non-persistent data store) beyond its own process caches.
// Usage: svg2pdf <in.svg> <out.pdf> <width> <height>
import AppKit
import WebKit

let a = CommandLine.arguments
guard a.count == 5, let w = Double(a[3]), let h = Double(a[4]) else {
    FileHandle.standardError.write("usage: svg2pdf <in.svg> <out.pdf> <width> <height>\n".data(using: .utf8)!); exit(2)
}
let svg = URL(fileURLWithPath: a[1]), out = URL(fileURLWithPath: a[2])

final class Done: NSObject, WKNavigationDelegate {
    let size: CGSize, out: URL
    init(size: CGSize, out: URL) { self.size = size; self.out = out }
    func webView(_ v: WKWebView, didFinish _: WKNavigation!) {
        let c = WKPDFConfiguration(); c.rect = CGRect(origin: .zero, size: size)
        v.createPDF(configuration: c) { r in
            switch r {
            case .success(let d): do { try d.write(to: self.out); exit(0) } catch { exit(1) }
            case .failure(let e): FileHandle.standardError.write("\(e)\n".data(using: .utf8)!); exit(1)
            }
        }
    }
    func webView(_ v: WKWebView, didFail _: WKNavigation!, withError e: Error) { exit(1) }
    func webView(_ v: WKWebView, didFailProvisionalNavigation _: WKNavigation!, withError e: Error) { exit(1) }
}
let app = NSApplication.shared
let config = WKWebViewConfiguration()
config.websiteDataStore = .nonPersistent()
let view = WKWebView(frame: CGRect(x: 0, y: 0, width: w, height: h), configuration: config)
let done = Done(size: CGSize(width: w, height: h), out: out); view.navigationDelegate = done
view.loadFileURL(svg, allowingReadAccessTo: svg.deletingLastPathComponent())
DispatchQueue.main.asyncAfter(deadline: .now() + 60) { exit(3) }
app.run()
