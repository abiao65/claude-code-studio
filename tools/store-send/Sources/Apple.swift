import Foundation

/// What App Store Connect holds for one app and version, read with GET requests only.
struct AppleState {
    var appName = ""
    var versionID: String?
    var versionState = "MISSING"
    var releaseType: String?
    var buildID: String?        // the build chosen for the version (read only: Owner chooses it)
    var wantedBuildID: String?  // the build named in the record, if Apple has it
    var wantedBuildState: String?
    var versionLocs: [String: (id: String, attrs: [String: String])] = [:]
    var infoID: String?
    var infoState: String?
    var infoLocs: [String: (id: String, attrs: [String: String])] = [:]
    var liveInfoLocs: [String: [String: String]] = [:]  // what customers see now, for the confirm screen only
    var reviewDetailID: String?
    var reviewNotes: String?
    var purchases: [String: String] = [:]
    var libraryID: String?
    var displayGroups: [String] = []
    var usPricePoints: [String] = []
    // language -> display group -> placements in order (placement id, image id, image reference name)
    var placements: [String: [String: [(id: String, image: String, ref: String)]]] = [:]
    var openSubmissions: [String] = []

    var liveState: [String: Any] {
        ["source": "App Store Connect", "read": today(), "version_state": versionState,
         "release_type": releaseType ?? "", "purchases": purchases, "display_groups": displayGroups,
         "us_price_points": usPricePoints]
    }
}

enum Apple {
    static let versionAttrs = ["description", "keywords", "promotionalText", "whatsNew", "supportUrl", "marketingUrl"]
    static let infoAttrs = ["name", "subtitle", "privacyPolicyUrl"]
    static let editableVersion: Set<String> = ["PREPARE_FOR_SUBMISSION", "DEVELOPER_REJECTED", "REJECTED", "METADATA_REJECTED"]
    static let editableInfo: Set<String> = ["PREPARE_FOR_SUBMISSION", "DEVELOPER_REJECTED", "REJECTED"]
    static let refPrefix = "store-send sha256:"

    static func q(_ s: String) -> String {
        s.addingPercentEncoding(withAllowedCharacters: .alphanumerics.union(CharacterSet(charactersIn: "-._~"))) ?? ""
    }

    static func strings(_ attrs: Any?, _ keys: [String]) -> [String: String] {
        let a = attrs as? [String: Any] ?? [:]
        var out: [String: String] = [:]
        for k in keys { if let v = a[k] as? String { out[k] = v } }
        return out
    }

    static func state(of v: [String: Any]) -> String {
        let a = v["attributes"] as? [String: Any] ?? [:]
        return (a["appVersionState"] as? String) ?? (a["appStoreState"] as? String) ?? "UNKNOWN"
    }

    /// The app check (DETAILS §16.1): Apple's own id for the app must equal the record's, exactly; never a name search.
    static func app(_ api: API, _ appID: String) throws -> String {
        let r: [String: Any]
        do { r = try api.call("GET", "/v1/apps/\(q(appID))") } catch let e as AppleError {
            throw stop("app check", "this key can't reach app \(appID) (HTTP \(e.status)); it refuses")
        }
        guard let d = r["data"] as? [String: Any], d["id"] as? String == appID else {
            throw stop("app check", "App Store Connect answered with another app; it refuses")
        }
        return ((d["attributes"] as? [String: Any])?["name"] as? String) ?? ""
    }

    /// Reads the record's app. When the API is the record's (api.appID == the record's App ID), the ids read here are
    /// the only ones a write may name (WriteList): the version, its languages, review detail and placements, the
    /// editable app information and its languages, and the asset library. Never the live app information.
    static func read(_ api: API, _ s: SendSet) throws -> AppleState {
        var st = AppleState()
        st.appName = try app(api, s.appID)
        let binding = api.appID == s.appID
        func bind(_ type: String, _ id: String?) { if binding { api.bind(type, id) } }
        let versions = try api.all("/v1/apps/\(q(s.appID))/appStoreVersions?filter[versionString]=\(q(s.version))&filter[platform]=\(q(s.platform))&limit=10")
        if versions.count > 1 { throw stop("gate 7 (state)", "App Store Connect has more than one version \(s.version)") }
        if let v = versions.first, let vid = v["id"] as? String {
            st.versionID = vid
            bind("appStoreVersions", vid)
            st.versionState = state(of: v)
            st.releaseType = (v["attributes"] as? [String: Any])?["releaseType"] as? String
            for l in try api.all("/v1/appStoreVersions/\(vid)/appStoreVersionLocalizations?limit=50") {
                let a = l["attributes"] as? [String: Any] ?? [:]
                if let loc = a["locale"] as? String, let id = l["id"] as? String {
                    st.versionLocs[loc] = (id, strings(a, versionAttrs))
                    bind("appStoreVersionLocalizations", id)
                }
            }
            let b = try api.call("GET", "/v1/appStoreVersions/\(vid)/build")
            st.buildID = (b["data"] as? [String: Any])?["id"] as? String
            if let rd = (try? api.call("GET", "/v1/appStoreVersions/\(vid)/appStoreReviewDetail"))?["data"] as? [String: Any] {
                st.reviewDetailID = rd["id"] as? String
                bind("appStoreReviewDetails", st.reviewDetailID)
                st.reviewNotes = (rd["attributes"] as? [String: Any])?["notes"] as? String
            }
            for l in st.versionLocs {
                for p in try placements(api, locID: l.value.id) {
                    st.placements[l.key, default: [:]][p.group, default: []].append((p.id, p.image, p.ref))
                    bind("appAssetLibraryPlacements", p.id)
                }
            }
        }
        var liveInfoID: String?
        for info in try api.all("/v1/apps/\(q(s.appID))/appInfos?limit=10") {
            let stt = (info["attributes"] as? [String: Any])?["state"] as? String ?? ""
            if editableInfo.contains(stt), let id = info["id"] as? String { st.infoID = id; st.infoState = stt }
            if stt == "READY_FOR_DISTRIBUTION" { liveInfoID = info["id"] as? String }
        }
        if st.infoID == nil, let lid = liveInfoID {
            for l in try api.all("/v1/appInfos/\(lid)/appInfoLocalizations?limit=50") {
                let a = l["attributes"] as? [String: Any] ?? [:]
                if let loc = a["locale"] as? String { st.liveInfoLocs[loc] = strings(a, infoAttrs) }
            }
        }
        if let iid = st.infoID {
            bind("appInfos", iid)
            for l in try api.all("/v1/appInfos/\(iid)/appInfoLocalizations?limit=50") {
                let a = l["attributes"] as? [String: Any] ?? [:]
                if let loc = a["locale"] as? String, let id = l["id"] as? String {
                    st.infoLocs[loc] = (id, strings(a, infoAttrs))
                    bind("appInfoLocalizations", id)
                }
            }
        }
        let builds = try api.all("/v1/builds?filter[app]=\(q(s.appID))&filter[version]=\(q(s.build))&filter[preReleaseVersion.version]=\(q(s.version))&limit=10")
        if let b = builds.first {
            st.wantedBuildID = b["id"] as? String
            st.wantedBuildState = (b["attributes"] as? [String: Any])?["processingState"] as? String
        }
        for p in try api.all("/v1/apps/\(q(s.appID))/inAppPurchasesV2?limit=200") {
            let a = p["attributes"] as? [String: Any] ?? [:]
            if let pid = a["productId"] as? String { st.purchases[pid] = a["state"] as? String ?? "UNKNOWN" }
        }
        let lib = try api.call("GET", "/v1/apps/\(q(s.appID))/assetLibrary")
        st.libraryID = (lib["data"] as? [String: Any])?["id"] as? String
        bind("appAssetLibraries", st.libraryID)
        let ref = try api.call("GET", "/v1/appAssetLibraryRefData?fields[appAssetLibraryRefData]=placementProfileGroups")
        for d in (ref["data"] as? [[String: Any]]) ?? [] {
            for g in ((d["attributes"] as? [String: Any])?["placementProfileGroups"] as? [[String: Any]]) ?? [] {
                if let id = (g["groupId"] as? String) ?? (g["id"] as? String) { st.displayGroups.append(id) }
            }
        }
        if s.priceUS != nil {
            for p in try api.all("/v1/apps/\(q(s.appID))/appPricePoints?filter[territory]=USA&limit=200") {
                if let c = (p["attributes"] as? [String: Any])?["customerPrice"] as? String { st.usPricePoints.append(c) }
            }
        }
        for r in try api.all("/v1/reviewSubmissions?filter[app]=\(q(s.appID))&filter[platform]=\(q(s.platform))&limit=50") {
            let stt = (r["attributes"] as? [String: Any])?["state"] as? String ?? ""
            if ["READY_FOR_REVIEW", "WAITING_FOR_REVIEW", "IN_REVIEW", "UNRESOLVED_ISSUES"].contains(stt) {
                st.openSubmissions.append(stt)
            }
        }
        return st
    }

    struct Placement { let id: String; let group: String; let image: String; let ref: String }

    static func placements(_ api: API, locID: String) throws -> [Placement] {
        let r = try api.call("GET", "/v1/appStoreVersionLocalizations/\(locID)/placements?include=image&sort=placementGroupPosition&limit=200")
        var refs: [String: String] = [:]
        for inc in (r["included"] as? [[String: Any]]) ?? [] {
            if let id = inc["id"] as? String { refs[id] = (inc["attributes"] as? [String: Any])?["referenceName"] as? String ?? "" }
        }
        return ((r["data"] as? [[String: Any]]) ?? []).compactMap { p in
            guard let id = p["id"] as? String,
                  let group = (p["attributes"] as? [String: Any])?["placementGroup"] as? String,
                  (p["attributes"] as? [String: Any])?["placementType"] as? String == "APP_SCREENSHOT" else { return nil }
            let img = ((p["relationships"] as? [String: Any])?["image"] as? [String: Any])?["data"] as? [String: Any]
            let iid = img?["id"] as? String ?? ""
            return Placement(id: id, group: group, image: iid, ref: refs[iid] ?? "")
        }
    }
}

/// One change the tool will make, shown on the confirm screen before anything is written.
struct Change {
    let what: String
    let old: String
    let new: String
}

enum Changes {
    static func list(_ s: SendSet, _ st: AppleState) -> [Change] {
        var c: [Change] = []
        if st.versionID == nil { c.append(Change(what: "version \(s.version)", old: "none", new: "NEW: created, Manually release")) }
        else if st.releaseType != "MANUAL" { c.append(Change(what: "release option", old: st.releaseType ?? "none", new: "MANUAL")) }
        for lang in s.languages {
            let want = s.localizations[lang] ?? [:]
            for k in Apple.versionAttrs + Apple.infoAttrs {
                guard let w = want[k] else { continue }
                let have = Apple.versionAttrs.contains(k) ? st.versionLocs[lang]?.attrs[k]
                    : (st.infoLocs[lang]?.attrs[k] ?? st.liveInfoLocs[lang]?[k])
                if (have ?? "") != w { c.append(Change(what: "\(k) (\(lang))", old: have ?? "none", new: w)) }
            }
            for (group, shots) in Dictionary(grouping: s.screenshots.filter { $0.language == lang }, by: \.display) {
                let wantRefs = shots.sorted { $0.position < $1.position }.map { Apple.refPrefix + $0.sha256 }
                let haveRefs = (st.placements[lang]?[group] ?? []).map(\.ref)
                if wantRefs != haveRefs {
                    let names = shots.sorted { $0.position < $1.position }.map { "\($0.position). \(($0.file as NSString).lastPathComponent)" }
                    c.append(Change(what: "screenshots \(group) (\(lang))", old: "\(haveRefs.count) placed",
                                    new: names.joined(separator: ", ")))
                }
            }
        }
        if let n = s.reviewNotes, n != (st.reviewNotes ?? "") { c.append(Change(what: "review notes", old: st.reviewNotes ?? "none", new: n)) }
        return c
    }

    /// The build is never a change store-send makes (plan of 29 Nov 2026, qa note 8): Owner chooses it in App Store
    /// Connect, so it is a line for him on the confirm screen and at the end, not a difference.
    static func buildLine(_ s: SendSet) -> String {
        "Then in App Store Connect: choose build \(s.version) (\(s.build)) and click Submit for Review."
    }

    /// For look: whether the version already has the record's build chosen.
    static func buildState(_ s: SendSet, _ st: AppleState) -> String {
        if let b = st.buildID, b == st.wantedBuildID { return "Build \(s.version) (\(s.build)) is chosen in App Store Connect." }
        return "Build: not chosen yet. " + buildLine(s)
    }

    /// Short fields in full; long ones as the lines that change.
    static func show(_ c: Change) -> [String] {
        if c.old.count + c.new.count < 160 && !c.old.contains("\n") && !c.new.contains("\n") {
            return ["  \(shown(c.what)): \"\(shown(c.old, max: Int.max))\" → \"\(shown(c.new, max: Int.max))\""]
        }
        let o = c.old.split(separator: "\n", omittingEmptySubsequences: false).map(String.init)
        let n = c.new.split(separator: "\n", omittingEmptySubsequences: false).map(String.init)
        var out = ["  \(shown(c.what)):"]
        for l in o where !n.contains(l) { out.append("    - \(shown(l, max: Int.max))") }
        for l in n where !o.contains(l) { out.append("    + \(shown(l, max: Int.max))") }
        return out
    }
}
