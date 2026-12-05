import Foundation

/// The one list of requests store-send may make (plan of 29 Nov 2026, "A write list in API.call", and the security
/// review's fixes 2, 3 and 5). Every request, GET included, must match one entry by exact method and anchored path, or
/// the tool stops before signing or sending it. A write must also have no query, a body of the entry's exact shape, and
/// only ids this run read for the record's app (or created). There is no way around the list, in any build.
///
/// Not on the list, so always refused: choosing a build (`/relationships/build`, or a build in any body), review
/// submissions and their items, in-app purchases and events, custom product pages, product page optimization,
/// nominations, prices and availability, and every /v2/ write. Owner chooses the build and clicks Submit himself.
enum WriteList {
    static let idPattern = "[A-Za-z0-9-]{1,64}"   // Apple's ids as the tool reads them: letters, digits, hyphens
    static let numPattern = "[0-9]{1,20}"         // an App ID

    /// Every GET the tool makes, as path patterns: N is an App ID, I an id. Queries are allowed on reads only.
    static let reads: [String] = [
        "/v1/apps", "/v1/apps/N", "/v1/apps/N/appStoreVersions", "/v1/apps/N/appInfos", "/v1/apps/N/inAppPurchasesV2",
        "/v1/apps/N/assetLibrary", "/v1/apps/N/appPricePoints", "/v1/apps/N/appPriceSchedule/manualPrices",
        "/v1/apps/N/betaGroups", "/v2/appAvailabilities/N",
        "/v1/appStoreVersions/I/appStoreVersionLocalizations", "/v1/appStoreVersions/I/build",
        "/v1/appStoreVersions/I/appStoreReviewDetail", "/v1/appStoreVersionLocalizations/I/placements",
        "/v1/appInfos/I/appInfoLocalizations", "/v1/builds", "/v1/appAssetLibraryRefData", "/v1/appAssetLibraryImages/I",
        "/v1/reviewSubmissions", "/v1/users", "/v1/userInvitations", "/v1/certificates", "/v1/bundleIds", "/v1/profiles",
    ]

    /// One relationship a write may carry: its name, the type of what it names, one or a list, and whether the id must
    /// be one this run created (library images).
    struct Rel {
        let name: String
        let type: String
        var many = false
    }

    struct Rule {
        let method: String
        let path: String           // pattern; at most one I, the path id
        var pathType: String? = nil  // the type the path id must be bound in
        let dataType: String?      // nil: the request has no body (DELETE)
        var idInBody = false       // data.id must equal the path id
        var attrs: ([String: Any]) -> Bool = { _ in false }
        var rels: [Rel] = []
        var bindsResult = false    // the id Apple answers with is added to the run's ids
    }

    static func strings(_ a: [String: Any], within allowed: Set<String>, required: Set<String> = []) -> Bool {
        let keys = Set(a.keys)
        return !keys.isEmpty && keys.isSubset(of: allowed) && required.isSubset(of: keys) && a.values.allSatisfy { $0 is String }
    }

    static func exactKeys(_ a: [String: Any], _ keys: Set<String>) -> Bool { Set(a.keys) == keys }

    static let writes: [Rule] = [
        // The version: made Manually release; only its release option changed afterwards.
        Rule(method: "POST", path: "/v1/appStoreVersions", dataType: "appStoreVersions",
             attrs: { a in exactKeys(a, ["platform", "versionString", "releaseType"])
                 && a.values.allSatisfy { $0 is String } && a["releaseType"] as? String == "MANUAL" },
             rels: [Rel(name: "app", type: "apps")], bindsResult: true),
        Rule(method: "PATCH", path: "/v1/appStoreVersions/I", pathType: "appStoreVersions", dataType: "appStoreVersions",
             idInBody: true, attrs: { a in exactKeys(a, ["releaseType"]) && a["releaseType"] as? String == "MANUAL" }),
        // Texts.
        Rule(method: "POST", path: "/v1/appStoreVersionLocalizations", dataType: "appStoreVersionLocalizations",
             attrs: { a in strings(a, within: Set(Apple.versionAttrs + ["locale"]), required: ["locale"]) },
             rels: [Rel(name: "appStoreVersion", type: "appStoreVersions")], bindsResult: true),
        Rule(method: "PATCH", path: "/v1/appStoreVersionLocalizations/I", pathType: "appStoreVersionLocalizations",
             dataType: "appStoreVersionLocalizations", idInBody: true,
             attrs: { a in strings(a, within: Set(Apple.versionAttrs)) }),
        Rule(method: "POST", path: "/v1/appInfoLocalizations", dataType: "appInfoLocalizations",
             attrs: { a in strings(a, within: Set(Apple.infoAttrs + ["locale"]), required: ["locale"]) },
             rels: [Rel(name: "appInfo", type: "appInfos")], bindsResult: true),
        Rule(method: "PATCH", path: "/v1/appInfoLocalizations/I", pathType: "appInfoLocalizations",
             dataType: "appInfoLocalizations", idInBody: true, attrs: { a in strings(a, within: Set(Apple.infoAttrs)) }),
        // Review notes only.
        Rule(method: "POST", path: "/v1/appStoreReviewDetails", dataType: "appStoreReviewDetails",
             attrs: { a in exactKeys(a, ["notes"]) && a["notes"] is String },
             rels: [Rel(name: "appStoreVersion", type: "appStoreVersions")], bindsResult: true),
        Rule(method: "PATCH", path: "/v1/appStoreReviewDetails/I", pathType: "appStoreReviewDetails",
             dataType: "appStoreReviewDetails", idInBody: true, attrs: { a in exactKeys(a, ["notes"]) && a["notes"] is String }),
        // Screenshots through the asset library.
        Rule(method: "POST", path: "/v1/appAssetLibraryImages", dataType: "appAssetLibraryImages",
             attrs: { a in exactKeys(a, ["category", "fileName", "fileSize", "referenceName"])
                 && a["category"] as? String == "APP_SCREENSHOTS_AND_PREVIEWS" && a["fileName"] is String
                 && a["fileSize"] is Int && (a["referenceName"] as? String)?.hasPrefix(Apple.refPrefix) == true },
             rels: [Rel(name: "assetLibrary", type: "appAssetLibraries")], bindsResult: true),
        Rule(method: "PATCH", path: "/v1/appAssetLibraryImages/I", pathType: "appAssetLibraryImages",
             dataType: "appAssetLibraryImages", idInBody: true,
             attrs: { a in exactKeys(a, ["uploaded"]) && a["uploaded"] as? Bool == true }),
        Rule(method: "DELETE", path: "/v1/appAssetLibraryImages/I", pathType: "appAssetLibraryImages", dataType: nil),
        Rule(method: "POST", path: "/v1/appAssetLibraryPlacements", dataType: "appAssetLibraryPlacements",
             attrs: { a in exactKeys(a, ["placementType", "placementGroup"])
                 && a["placementType"] as? String == "APP_SCREENSHOT" && a["placementGroup"] is String },
             rels: [Rel(name: "image", type: "appAssetLibraryImages"),
                    Rel(name: "appStoreVersionLocalization", type: "appStoreVersionLocalizations")], bindsResult: true),
        Rule(method: "DELETE", path: "/v1/appAssetLibraryPlacements/I", pathType: "appAssetLibraryPlacements", dataType: nil),
        Rule(method: "POST", path: "/v1/appAssetLibraryPlacementOrderingRequests",
             dataType: "appAssetLibraryPlacementOrderingRequests",
             attrs: { a in exactKeys(a, ["placementGroup"]) && a["placementGroup"] is String },
             rels: [Rel(name: "orderedPlacements", type: "appAssetLibraryPlacements", many: true),
                    Rel(name: "appStoreVersionLocalization", type: "appStoreVersionLocalizations")]),
    ]

    /// The anchored regular expression for a path pattern; the I segment is captured.
    static func regex(_ pattern: String) -> String {
        let parts = pattern.split(separator: "/", omittingEmptySubsequences: false).map { seg -> String in
            switch seg {
            case "N": return numPattern
            case "I": return "(" + idPattern + ")"
            default: return NSRegularExpression.escapedPattern(for: String(seg))
            }
        }
        return "^" + parts.joined(separator: "/") + "\\z"  // \z: the very end; "$" would also match before a final line break
    }

    static func match(_ pattern: String, _ path: String) -> String?? {
        guard let rx = try? NSRegularExpression(pattern: regex(pattern)) else { return nil }
        let ns = path as NSString
        guard let m = rx.firstMatch(in: path, range: NSRange(location: 0, length: ns.length)) else { return nil }
        if m.numberOfRanges > 1, m.range(at: 1).location != NSNotFound { return .some(ns.substring(with: m.range(at: 1))) }
        return .some(nil)
    }

    static func refuse(_ method: String, _ path: String, _ why: String) -> Stop {
        stop("write list", "\(shown(method, max: 10)) \(shown(path, max: 200)) isn't on store-send's list (\(why)); nothing was sent")
    }

    /// Anywhere in a body: a key or a type naming a build. Refused whatever the entry says.
    static func namesBuild(_ v: Any) -> Bool {
        if let d = v as? [String: Any] {
            if d.keys.contains(where: { $0.lowercased() == "build" || $0.lowercased() == "builds" }) { return true }
            if (d["type"] as? String)?.lowercased() == "builds" { return true }
            return d.values.contains(where: namesBuild)
        }
        if let a = v as? [Any] { return a.contains(where: namesBuild) }
        return false
    }

    /// The request's entry, or a Stop before anything is sent. nil for a read.
    static func admit(_ method: String, _ path: String, _ body: [String: Any]?, _ api: API) throws -> Rule? {
        // Plain printable ASCII only: no line break, tab, space, control character or anything beyond ASCII.
        guard path.unicodeScalars.allSatisfy({ $0.value > 0x20 && $0.value < 0x7f }),
              method.unicodeScalars.allSatisfy({ $0.value > 0x20 && $0.value < 0x7f }) else {
            throw refuse(method, path, "a control or non-ASCII character")
        }
        let rawPath = String(path.split(separator: "?", maxSplits: 1, omittingEmptySubsequences: false).first ?? "")
        guard !path.contains(".."), !path.contains("#"), !rawPath.contains("%"), path.hasPrefix("/v1/") || path.hasPrefix("/v2/") else {
            throw refuse(method, path, "a malformed path")
        }
        if method == "GET" {
            guard body == nil else { throw refuse(method, path, "a read with a body") }
            guard reads.contains(where: { match($0, rawPath) != nil }) else { throw refuse(method, path, "a read not on the list") }
            return nil
        }
        guard rawPath == path else { throw refuse(method, path, "a query on a write") }
        guard path.hasPrefix("/v1/") else { throw refuse(method, path, "a /v2/ write") }
        if let body, namesBuild(body) { throw refuse(method, path, "a write naming a build: Owner chooses the build") }
        var found: (Rule, String?)?
        for r in writes where r.method == method {
            if let m = match(r.path, path) { found = (r, m); break }
        }
        guard let (rule, pathID) = found else { throw refuse(method, path, "no entry for this method and path") }
        if let t = rule.pathType {
            guard let pid = pathID, api.isBound(t, pid) else {
                throw refuse(method, path, "an id this run didn't read for the record's app")
            }
        }
        guard let dataType = rule.dataType else {
            guard body == nil else { throw refuse(method, path, "a body where none belongs") }
            return rule
        }
        guard let body, exactKeys(body, ["data"]), let data = body["data"] as? [String: Any],
              Set(data.keys).isSubset(of: ["type", "id", "attributes", "relationships"]),
              data["type"] as? String == dataType else {
            throw refuse(method, path, "a body of the wrong shape")
        }
        if rule.idInBody {
            guard let pid = pathID, data["id"] as? String == pid else { throw refuse(method, path, "the body's id isn't the path's") }
        } else if data["id"] != nil {
            throw refuse(method, path, "an id in a new resource's body")
        }
        guard let attrs = data["attributes"] as? [String: Any], rule.attrs(attrs) else {
            throw refuse(method, path, "attributes outside the entry's shape")
        }
        if rule.rels.isEmpty {
            guard data["relationships"] == nil else { throw refuse(method, path, "relationships where none belong") }
        } else {
            guard let rels = data["relationships"] as? [String: Any], Set(rels.keys) == Set(rule.rels.map(\.name)) else {
                throw refuse(method, path, "relationships outside the entry's shape")
            }
            for r in rule.rels {
                guard let wrap = rels[r.name] as? [String: Any], exactKeys(wrap, ["data"]) else {
                    throw refuse(method, path, "a relationship of the wrong shape")
                }
                let refs: [Any]
                if r.many {
                    guard let list = wrap["data"] as? [Any], !list.isEmpty else { throw refuse(method, path, "an empty list") }
                    refs = list
                } else {
                    guard let one = wrap["data"] as? [String: Any] else { throw refuse(method, path, "a relationship of the wrong shape") }
                    refs = [one]
                }
                for ref in refs {
                    guard let d = ref as? [String: Any], exactKeys(d, ["type", "id"]), d["type"] as? String == r.type,
                          let id = d["id"] as? String, api.isBound(r.type, id) else {
                        throw refuse(method, path, "a relationship naming an id this run didn't read for the record's app")
                    }
                }
            }
        }
        return rule
    }
}
