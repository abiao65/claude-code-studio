import Foundation

/// The send set the installed check prints on a strict pass (DETAILS §3). The tool never reads the record itself.
struct SendSet {
    let bytes: Data
    let code: String
    let appID: String
    let platform: String
    let version: String
    let build: String
    let languages: [String]
    let localizations: [String: [String: String]]
    let reviewNotes: String?
    let screenshots: [Shot]
    let priceUS: String?

    struct Shot {
        let file: String
        let sha256: String
        let language: String
        let display: String
        let position: Int
    }

    init(bytes: Data) throws {
        guard let o = (try? JSONSerialization.jsonObject(with: bytes)) as? [String: Any],
              o["schema"] as? String == "store-send/1",
              let app = o["app_id"] as? String, app.allSatisfy(\.isNumber), !app.isEmpty,
              let platform = o["platform"] as? String, let version = o["version"] as? String,
              let build = o["build"] as? String, o["release_type"] as? String == "MANUAL",
              let langs = o["languages"] as? [String], let locs = o["localizations"] as? [String: [String: String]]
        else { throw stop("gate 4 (check)", "the check's send set can't be read") }
        self.bytes = bytes
        code = sha256Hex(bytes)
        appID = app
        self.platform = platform
        self.version = version
        self.build = build
        languages = langs
        localizations = locs
        reviewNotes = o["review_notes"] as? String
        screenshots = ((o["screenshots"] as? [[String: Any]]) ?? []).map {
            Shot(file: $0["file"] as? String ?? "", sha256: $0["sha256"] as? String ?? "",
                 language: $0["language"] as? String ?? "", display: $0["display"] as? String ?? "",
                 position: $0["position"] as? Int ?? 0)
        }
        priceUS = (o["price"] as? [String: Any])?["us"] as? String
    }

    var shortCode: String { String(code.prefix(Config.sendCodeShown)) }
}

enum Check {
    struct Result {
        let status: Int32
        let report: String
        let set: SendSet?
    }

    /// Runs the installed check, by absolute path, with a fixed environment, the record's bytes (and Apple's live
    /// state) on its input, and "/" as its working folder.
    static func run(record: Data, path: String, root: String, liveState: [String: Any]?, command: String) throws -> Result {
        var args = ["-I", Config.installedCheck, "--strict", "--record", "-", "--record-path", path, "--repo-root", root,
                    "--send-set", "--command", command]
        var input = record
        if let liveState {
            args += ["--live-state", "-"]
            input = try JSONSerialization.data(withJSONObject: ["record": record.base64EncodedString(), "live_state": liveState],
                                               options: [.sortedKeys])
        }
        #if STANDIN
        args += Config.testCheckArgs
        #endif
        let r = try runProgram(Config.python, args, input: input, cwd: "/")
        let report = String(decoding: r.err, as: UTF8.self)
        var set: SendSet?
        if !r.out.isEmpty {
            var line = r.out
            if line.last == 0x0a { line.removeLast() }
            set = try SendSet(bytes: line)
        }
        return Result(status: r.status, report: report, set: set)
    }
}
