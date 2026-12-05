import Foundation

/// The writes of `submit --stop-before-review`, run only after Owner has typed the version (gate 10). Every write
/// stops the run at the first refusal from Apple, and every one must pass the write list (WriteList). Nothing is ever
/// submitted for review and no build is chosen: both stay Owner's, in App Store Connect.
enum Writer {
    static func rel(_ type: String, _ id: String) -> [String: Any] { ["data": ["type": type, "id": id]] }

    static func apply(_ api: API, _ s: SendSet, _ start: AppleState, shots: [String: Data], log: inout [String]) throws -> AppleState {
        var st = start
        // 1. The version: created now (never before the typed yes), Manually release.
        if st.versionID == nil {
            let r = try api.call("POST", "/v1/appStoreVersions", body: ["data": [
                "type": "appStoreVersions",
                "attributes": ["platform": s.platform, "versionString": s.version, "releaseType": "MANUAL"],
                "relationships": ["app": rel("apps", s.appID)],
            ]])
            guard let vid = (r["data"] as? [String: Any])?["id"] as? String else { throw stop("write", "the new version has no id") }
            log.append("created version \(s.version)")
            st = try Apple.read(api, s)
            if st.versionID != vid { throw stop("write", "the new version doesn't read back") }
        } else if st.releaseType != "MANUAL", let vid = st.versionID {
            try api.call("PATCH", "/v1/appStoreVersions/\(vid)", body: ["data": [
                "type": "appStoreVersions", "id": vid, "attributes": ["releaseType": "MANUAL"]]])
            log.append("release option: MANUAL")
        }
        guard let vid = st.versionID else { throw stop("write", "no version") }
        // 2. The build is never chosen here: Owner chooses it in App Store Connect (plan of 29 Nov 2026; the write
        //    list refuses it too). Gate 7 has checked it is processed, so he can.
        // 3. Texts, language by language: the version's, then the app information's (the editable one only).
        guard let iid = st.infoID else { throw stop("write", "App Store Connect has no editable app information") }
        for lang in s.languages {
            let want = s.localizations[lang] ?? [:]
            var vAttrs: [String: String] = [:], iAttrs: [String: String] = [:]
            for k in Apple.versionAttrs { if let w = want[k], st.versionLocs[lang]?.attrs[k] != w { vAttrs[k] = w } }
            for k in Apple.infoAttrs { if let w = want[k], st.infoLocs[lang]?.attrs[k] != w { iAttrs[k] = w } }
            if let loc = st.versionLocs[lang] {
                if !vAttrs.isEmpty {
                    try api.call("PATCH", "/v1/appStoreVersionLocalizations/\(loc.id)", body: ["data": [
                        "type": "appStoreVersionLocalizations", "id": loc.id, "attributes": vAttrs]])
                }
            } else {
                var a: [String: Any] = vAttrs
                a["locale"] = lang
                try api.call("POST", "/v1/appStoreVersionLocalizations", body: ["data": [
                    "type": "appStoreVersionLocalizations", "attributes": a,
                    "relationships": ["appStoreVersion": rel("appStoreVersions", vid)]]])
            }
            if let loc = st.infoLocs[lang] {
                if !iAttrs.isEmpty {
                    try api.call("PATCH", "/v1/appInfoLocalizations/\(loc.id)", body: ["data": [
                        "type": "appInfoLocalizations", "id": loc.id, "attributes": iAttrs]])
                }
            } else {
                var a: [String: Any] = iAttrs
                a["locale"] = lang
                try api.call("POST", "/v1/appInfoLocalizations", body: ["data": [
                    "type": "appInfoLocalizations", "attributes": a, "relationships": ["appInfo": rel("appInfos", iid)]]])
            }
            if !vAttrs.isEmpty || !iAttrs.isEmpty || st.versionLocs[lang] == nil { log.append("texts (\(lang))") }
        }
        // 4. Review notes only (never the contact or demo fields).
        if let n = s.reviewNotes, n != (st.reviewNotes ?? "") {
            if let rid = st.reviewDetailID {
                try api.call("PATCH", "/v1/appStoreReviewDetails/\(rid)", body: ["data": [
                    "type": "appStoreReviewDetails", "id": rid, "attributes": ["notes": n]]])
            } else {
                try api.call("POST", "/v1/appStoreReviewDetails", body: ["data": [
                    "type": "appStoreReviewDetails", "attributes": ["notes": n],
                    "relationships": ["appStoreVersion": rel("appStoreVersions", vid)]]])
            }
            log.append("review notes")
        }
        // 5. Screenshots, placed to match the send set exactly.
        st = try Apple.read(api, s)
        try screenshots(api, s, st, shots: shots, log: &log)
        return try Apple.read(api, s)
    }

    static func screenshots(_ api: API, _ s: SendSet, _ st: AppleState, shots: [String: Data], log: inout [String]) throws {
        guard let lib = st.libraryID else { throw stop("write", "the app has no asset library") }
        for lang in s.languages {
            guard let locID = st.versionLocs[lang]?.id else { throw stop("write", "no localization \(lang) after the texts") }
            let byGroup = Dictionary(grouping: s.screenshots.filter { $0.language == lang }, by: \.display)
            for (group, wanted) in byGroup.sorted(by: { $0.key < $1.key }) {
                if wanted.count > 10 { throw stop("write", "more than 10 screenshots for \(group)") }
                let ordered = wanted.sorted { $0.position < $1.position }
                let wantRefs = ordered.map { Apple.refPrefix + $0.sha256 }
                var current = st.placements[lang]?[group] ?? []
                if current.map(\.ref) == wantRefs { continue }
                // Remove what isn't wanted (placements first, never an asset that still has them).
                for p in current where !wantRefs.contains(p.ref) {
                    try api.call("DELETE", "/v1/appAssetLibraryPlacements/\(p.id)")
                }
                current = current.filter { wantRefs.contains($0.ref) }
                var placementFor: [String: String] = [:]
                for p in current { placementFor[p.ref] = p.id }
                for shot in ordered where placementFor[Apple.refPrefix + shot.sha256] == nil {
                    guard let data = shots[shot.sha256] else { throw stop("write", "a screenshot's bytes are missing") }
                    let imageID = try image(api, lib: lib, shot: shot, data: data)
                    let r = try api.call("POST", "/v1/appAssetLibraryPlacements", body: ["data": [
                        "type": "appAssetLibraryPlacements",
                        "attributes": ["placementType": "APP_SCREENSHOT", "placementGroup": group],
                        "relationships": ["image": rel("appAssetLibraryImages", imageID),
                                          "appStoreVersionLocalization": rel("appStoreVersionLocalizations", locID)]]])
                    guard let pid = (r["data"] as? [String: Any])?["id"] as? String else { throw stop("write", "a placement has no id") }
                    placementFor[Apple.refPrefix + shot.sha256] = pid
                }
                let order = wantRefs.compactMap { placementFor[$0] }.map { ["type": "appAssetLibraryPlacements", "id": $0] }
                try api.call("POST", "/v1/appAssetLibraryPlacementOrderingRequests", body: ["data": [
                    "type": "appAssetLibraryPlacementOrderingRequests", "attributes": ["placementGroup": group],
                    "relationships": ["orderedPlacements": ["data": order],
                                      "appStoreVersionLocalization": rel("appStoreVersionLocalizations", locID)]]])
                log.append("screenshots \(group) (\(lang)): \(ordered.count)")
            }
        }
    }

    /// The library image for a screenshot: one already made from the same bytes, or a new upload.
    static func image(_ api: API, lib: String, shot: SendSet.Shot, data: Data) throws -> String {
        let ref = Apple.refPrefix + shot.sha256
        // Never reused by name: a library image of the same name could hold other bytes (security review); the
        // bytes the check hashed are uploaded each time a placement is made.
        let r = try api.call("POST", "/v1/appAssetLibraryImages", body: ["data": [
            "type": "appAssetLibraryImages",
            "attributes": ["category": "APP_SCREENSHOTS_AND_PREVIEWS", "fileName": (shot.file as NSString).lastPathComponent,
                           "fileSize": data.count, "referenceName": ref],
            "relationships": ["assetLibrary": rel("appAssetLibraries", lib)]]])
        guard let d = r["data"] as? [String: Any], let id = d["id"] as? String,
              let ops = (d["attributes"] as? [String: Any])?["uploadOperations"] as? [[String: Any]], !ops.isEmpty else {
            throw stop("write", "the image reservation has no upload operations")
        }
        for op in ops { try api.upload(op, data) }
        try api.call("PATCH", "/v1/appAssetLibraryImages/\(id)", body: ["data": [
            "type": "appAssetLibraryImages", "id": id, "attributes": ["uploaded": true]]])
        // Processing is asynchronous (Apple: "from a few seconds up to a few minutes"); polled every 3 s for up to
        // 5 minutes (unsourced, picked in the build; see the feature page).
        for _ in 0..<100 {
            let g = try api.call("GET", "/v1/appAssetLibraryImages/\(id)")
            let stt = ((g["data"] as? [String: Any])?["attributes"] as? [String: Any])?["state"] as? String ?? ""
            if stt == "PREPARE_FOR_SUBMISSION" { return id }
            if stt == "FAILED" {
                try? api.call("DELETE", "/v1/appAssetLibraryImages/\(id)")
                throw stop("write", "Apple couldn't process \((shot.file as NSString).lastPathComponent) (FAILED); the image was deleted, the run stops")
            }
            Thread.sleep(forTimeInterval: Config.isTestBuild ? 0.05 : 3)
        }
        throw stop("write", "Apple is still processing a screenshot after 5 minutes; run again later")
    }

    /// The read-back: everything the send set names, as Apple now holds it.
    static func differences(_ s: SendSet, _ st: AppleState) -> [Change] {
        var d = Changes.list(s, st)
        if st.versionID != nil && !Apple.editableVersion.contains(st.versionState) {
            d.append(Change(what: "version state", old: st.versionState, new: "an editable state"))
        }
        return d
    }
    // No submit: store-send fills in and stops. Owner chooses the build and clicks Submit for Review himself
    // (his rule of 24 Nov 2026; plan of 29 Nov 2026). The write list refuses review submissions.
}
