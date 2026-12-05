import CryptoKit
import Foundation

/// Sign-ins for each request: ES256 JSON Web Tokens made in memory, two minutes each, for an INDIVIDUAL key only
/// (Apple, "Generating tokens for API requests": "Individual keys don't use the Issuer ID key iss, but do require the
/// Subject key sub", whose value is "user"; "an appropriate lifetime for a token you use for a one-off request is two
/// minutes"). A team key (a payload stored with an issuer) is refused here too. Never printed.
struct Signer {
    let key: P256.Signing.PrivateKey
    let keyID: String

    init(_ p: KeyPayload) throws {
        if p.issuer_id != nil { throw stop("key", "a team key: store-send takes only an individual key") }
        guard p.key_id.range(of: "^(?:[A-Z0-9]{10}|[A-Z0-9]{12})$", options: .regularExpression) != nil else {
            throw stop("key", "the stored Key ID isn't 10 or 12 capitals and digits")
        }
        guard let k = try? P256.Signing.PrivateKey(pemRepresentation: p.pem) else {
            throw stop("key", "the stored key isn't a P-256 private key")
        }
        key = k
        keyID = p.key_id
    }

    func token() throws -> String {
        func b64(_ d: Data) -> String {
            d.base64EncodedString().replacingOccurrences(of: "+", with: "-").replacingOccurrences(of: "/", with: "_")
                .replacingOccurrences(of: "=", with: "")
        }
        let now = Int(Date().timeIntervalSince1970)
        let header = try JSONSerialization.data(withJSONObject: ["alg": "ES256", "kid": keyID, "typ": "JWT"], options: [.sortedKeys])
        // No "iss": Apple's token for an individual key carries "sub": "user" instead.
        let payload = try JSONSerialization.data(withJSONObject: [
            "sub": "user", "iat": now, "exp": now + Int(Config.tokenLifetime), "aud": "appstoreconnect-v1",
        ], options: [.sortedKeys])
        let input = b64(header) + "." + b64(payload)
        let sig = try key.signature(for: Data(input.utf8))
        return input + "." + b64(sig.rawRepresentation)
    }
}

/// Refuses every redirect, as the check does for its own requests.
final class NoRedirects: NSObject, URLSessionTaskDelegate {
    func urlSession(_ session: URLSession, task: URLSessionTask, willPerformHTTPRedirection response: HTTPURLResponse,
                    newRequest request: URLRequest, completionHandler: @escaping (URLRequest?) -> Void) {
        completionHandler(nil)
    }
}

struct AppleError: Error {
    let status: Int
    let code: String
    let title: String
    let detail: String
    var shownText: String { "HTTP \(status) \(shown(code, max: 80)): \(shown(title, max: 160)) \(shown(detail, max: 300))" }
}

final class API {
    let signer: Signer
    let session: URLSession
    /// The record's app, or nil (look --all-apps): with nil, no id is ever bound, so no write can pass the list.
    let appID: String?
    var log: [String] = []  // method and path of every request, for the run file; no query secrets, no addresses
    /// The ids this run read for the record's app, by Apple's type, plus what it created (security review of 29 Nov
    /// 2026, fix 3). Every write's path id and relationship ids must be in here.
    private(set) var bound: [String: Set<String>] = [:]
    /// Library images this run created: the only ones it may mark uploaded or delete.
    private(set) var createdImages: Set<String> = []

    init(_ signer: Signer, appID: String?) {
        self.signer = signer
        self.appID = appID
        if let appID { bound["apps"] = [appID] }
        let c = URLSessionConfiguration.ephemeral
        c.urlCache = nil
        c.httpCookieStorage = nil
        c.httpShouldSetCookies = false
        c.connectionProxyDictionary = [:]  // no proxy, whatever the system says
        c.timeoutIntervalForRequest = 60
        session = URLSession(configuration: c, delegate: NoRedirects(), delegateQueue: nil)
    }

    /// Records an id read for the record's app (Apple.read only). Without a record's app it does nothing.
    func bind(_ type: String, _ id: String?) {
        guard appID != nil, let id, !id.isEmpty else { return }
        bound[type, default: []].insert(id)
    }

    func isBound(_ type: String, _ id: String) -> Bool {
        if type == "appAssetLibraryImages" { return createdImages.contains(id) }
        return bound[type]?.contains(id) ?? false
    }

    private func perform(_ req: URLRequest) throws -> (Int, Data) {
        var result: (Int, Data)?
        var failure: Error?
        let done = DispatchSemaphore(value: 0)
        session.dataTask(with: req) { data, resp, err in
            if let err { failure = err } else if let http = resp as? HTTPURLResponse {
                result = (http.statusCode, data ?? Data())
            }
            done.signal()
        }.resume()
        done.wait()
        if let failure { throw stop("network", "the request failed: \(shown(failure.localizedDescription, max: 200))") }
        guard let result else { throw stop("network", "no answer") }
        return result
    }

    /// One call to App Store Connect. path starts with /v1/…; body is JSON. Every request must match the tool's list
    /// (WriteList) before it is signed or sent. Answers other than 2xx become AppleError.
    @discardableResult
    func call(_ method: String, _ path: String, body: [String: Any]? = nil) throws -> [String: Any] {
        let rule = try WriteList.admit(method, path, body, self)
        let rawPath = String(path.split(separator: "?", maxSplits: 1, omittingEmptySubsequences: false).first ?? "")
        guard let url = URL(string: Config.apiBase + path),
              let comps = URLComponents(url: url, resolvingAgainstBaseURL: false),
              comps.percentEncodedPath == rawPath, comps.fragment == nil else { throw stop("network", "bad path") }
        if method != "GET" {
            guard comps.query == nil, url.absoluteString == Config.apiBase + path else { throw stop("network", "bad path") }
        }
        var req = URLRequest(url: url)
        req.httpMethod = method
        req.setValue("Bearer " + (try signer.token()), forHTTPHeaderField: "Authorization")
        if let body {
            req.httpBody = try JSONSerialization.data(withJSONObject: body, options: [.sortedKeys])
            req.setValue("application/json", forHTTPHeaderField: "Content-Type")
        }
        log.append("\(method) \(rawPath)")
        let (status, data) = try perform(req)
        if (200...299).contains(status) {
            let obj = data.isEmpty ? [:] : ((try? JSONSerialization.jsonObject(with: data)) as? [String: Any] ?? [:])
            if let rule, rule.bindsResult, appID != nil, let d = obj["data"] as? [String: Any],
               d["type"] as? String == rule.dataType, let id = d["id"] as? String, !id.isEmpty {
                if rule.dataType == "appAssetLibraryImages" { createdImages.insert(id) } else { bound[rule.dataType!, default: []].insert(id) }
            }
            return obj
        }
        let obj = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any]
        let first = (obj?["errors"] as? [[String: Any]])?.first
        throw AppleError(status: status, code: first?["code"] as? String ?? "", title: first?["title"] as? String ?? "",
                         detail: first?["detail"] as? String ?? "")
    }

    /// Every page of a list.
    func all(_ path: String) throws -> [[String: Any]] {
        var items: [[String: Any]] = []
        var next: String? = path
        var pages = 0
        while let p = next, pages < 50 {
            let r = try call("GET", p)
            items += (r["data"] as? [[String: Any]]) ?? []
            if let n = (r["links"] as? [String: Any])?["next"] as? String, let u = URL(string: n),
               u.host == URL(string: Config.apiBase)?.host {
                next = u.path + (u.query.map { "?" + $0 } ?? "")
            } else { next = nil }
            pages += 1
        }
        return items
    }

    /// Uploads one part to an address Apple gave. Accepted only over https on Apple's upload hosts (test build:
    /// 127.0.0.1 only), and only as a PUT. The address is never printed or written down (Apple: "don't share the URLs").
    func upload(_ op: [String: Any], _ data: Data) throws {
        guard let s = op["url"] as? String, let url = URL(string: s), let host = url.host else {
            throw stop("upload", "an upload operation without an address")
        }
        #if STANDIN
        guard url.scheme == "http", host == "127.0.0.1" else { throw stop("upload", "an upload address off this Mac") }
        #else
        guard url.scheme == "https", host.hasSuffix(Config.uploadHostSuffix) else {
            throw stop("upload", "an upload address that isn't Apple's upload host")
        }
        #endif
        guard (op["method"] as? String ?? "PUT") == "PUT" else { throw stop("upload", "an upload operation that isn't a PUT") }
        let offset = (op["offset"] as? Int) ?? 0
        let length = (op["length"] as? Int) ?? data.count
        guard offset >= 0, length >= 0, offset + length <= data.count else { throw stop("upload", "a part outside the file") }
        var req = URLRequest(url: url)
        req.httpMethod = "PUT"
        for h in (op["requestHeaders"] as? [[String: Any]]) ?? [] {
            if let n = h["name"] as? String, let v = h["value"] as? String, n.lowercased() != "authorization" {
                req.setValue(v, forHTTPHeaderField: n)
            }
        }
        req.httpBody = data.subdata(in: offset..<(offset + length))
        log.append("PUT (upload part \(offset)+\(length))")
        var tries = 0
        while true {
            tries += 1
            // A few tries at most, on an HTTP failure or a lost connection (unsourced, picked in the build; see
            // the feature page).
            var why = ""
            do {
                let (status, _) = try perform(req)
                if (200...299).contains(status) { return }
                why = "HTTP \(status)"
            } catch let e as Stop { why = e.why }
            if tries >= 3 { throw stop("upload", "a part failed \(tries) times (\(why))") }
        }
    }
}
