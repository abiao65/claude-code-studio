import Foundation
import Security

// Commands: setup, look, look --all-apps, submit --stop-before-review; and, for install.sh only, rebind and verify-key.
// Every command checks gates 1 and 2 first. Nothing is written to Apple except by `submit`, after gate 10, and only
// writes on the write list (WriteList.swift). It signs in with an individual key only. It never chooses the build and
// never submits for review: Owner does both in App Store Connect (plan of 29 Nov 2026).

let usage = """
usage: store-send setup --record <record>
       store-send look --record <record>
       store-send look --all-apps --record <record>   (the run file goes beside it)
       store-send submit --record <record> --stop-before-review
"""

func argValue(_ name: String, _ args: [String]) -> String? {
    guard let i = args.firstIndex(of: name), i + 1 < args.count else { return nil }
    return args[i + 1]
}

func startChecks(needCheck: Bool) throws -> StartChecks.Manifest {
    try StartChecks.terminal()
    try StartChecks.environment()
    try StartChecks.hardened()
    try StartChecks.installedPlaces()
    let m = try StartChecks.manifest()
    if needCheck { try StartChecks.check(m) }
    return m
}

func recordInput(_ args: [String]) throws -> (path: String, root: String, bytes: Data) {
    guard let p = argValue("--record", args), p.hasPrefix("/") else { throw stop("record", "give the record's full path with --record") }
    var st = stat()
    guard lstat(p, &st) == 0, st.st_mode & S_IFMT == S_IFREG, let data = FileManager.default.contents(atPath: p) else {
        throw stop("record", "the record isn't a plain file")
    }
    // The path as the disk has it: no link, no "..", so this tool and the check mean the same file and repository.
    guard realPath(p) == p else {
        throw stop("record", "give the record's real path: \(shown(realPath(p) ?? p))")
    }
    guard let root = repoRoot(of: p) else { throw stop("record", "the record isn't inside a repository") }
    return (p, root, data)
}

/// Gate 5, then the key read in this process and the keychain locked again.
func readKey() throws -> (Signer, String) {
    let kc = try Keychain.lockThenUnlock(Config.keychainPath)
    defer { Keychain.lock(kc) }
    let (name, payload) = try Keychain.readKey(kc)
    return (try Signer(payload), name)
}

func screenshotBytes(_ s: SendSet, root: String) throws -> [String: Data] {
    var out: [String: Data] = [:]
    for shot in s.screenshots {
        let path = (root as NSString).appendingPathComponent(shot.file)
        guard !shot.file.contains(".."), let d = FileManager.default.contents(atPath: path) else {
            throw stop("gate 4 (screenshots)", "\(shown(shot.file)) can't be read")
        }
        if sha256Hex(d) != shot.sha256 { throw stop("gate 4 (screenshots)", "\(shown(shot.file)) changed after the check: nothing is uploaded") }
        out[shot.sha256] = d
    }
    return out
}

func runFile(record: String, command: String, set: SendSet?, state: AppleState?, changes: [Change], log: [String],
             apiLog: [String], result: String) {
    let dir = (record as NSString).deletingLastPathComponent
    let path = dir + "/sent-\(nowStamp())-\(command).md"
    var t = "# store-send \(command), \(nowStamp())\n\n"
    t += "Result: \(shown(result))\n\n"
    if let set { t += "Version \(set.version) (\(set.build)), send code \(set.shortCode)\n\n" }
    if let state { t += "App Store Connect: version \(state.versionState), release \(state.releaseType ?? "none")\n\n" }
    t += "## Changes\n" + (changes.isEmpty ? "none\n" : changes.flatMap(Changes.show).joined(separator: "\n") + "\n")
    t += "\n## Done\n" + (log.isEmpty ? "nothing\n" : log.map { "- " + shown($0) }.joined(separator: "\n") + "\n")
    t += "\n## Requests\n" + apiLog.map { "- " + $0 }.joined(separator: "\n") + "\n"
    do {
        try writeNewFile(path, Data(t.utf8))
        Term.say("Run file: \(path)")
    } catch {
        Term.say("WARNING: the run file couldn't be written at \(path); copy this screen instead")
    }
}

func appAllowed(_ s: SendSet, _ m: StartChecks.Manifest, root: String) throws {
    guard let folder = m.apps[s.appID] else {
        throw stop("app list", "app \(s.appID) isn't on the studio's list in the install manifest; it refuses")
    }
    // The record's own repository must be that app's, by real path: not another app's, not a copy, not a worktree.
    guard let home = realPath(folder), let here = realPath(root), home == here else {
        throw stop("app list", "app \(s.appID)'s record must be in \(folder), not in \(shown(root)); it refuses")
    }
}

func look(_ args: [String]) throws {
    let m = try startChecks(needCheck: false)
    if args.contains("--all-apps") { return try lookAll(m, args) }
    let r = try recordInput(args)
    let pre = try Check.run(record: r.bytes, path: r.path, root: r.root, liveState: nil, command: "look")
    guard let s = pre.set else { Term.say(shownLines(pre.report)); throw stop("look", "the check gave no send set") }
    try appAllowed(s, m, root: r.root)
    let (signer, _) = try readKey()
    let api = API(signer, appID: s.appID)
    let st = try Apple.read(api, s)
    Term.say("\(shown(st.appName)) \(s.version): \(st.versionState), release \(st.releaseType ?? "none")")
    let changes = Changes.list(s, st)
    Term.say(changes.isEmpty ? "App Store Connect matches the record." : "Differences from the record:")
    for c in changes { Changes.show(c).forEach(Term.say) }
    Term.say(Changes.buildState(s, st))
    Term.say("Check: " + (pre.status == 0 ? "strict pass" : "not passing (see below)"))
    if pre.status != 0 { Term.say(shownLines(pre.report)) }
}

/// The sweep after a possible leak (DETAILS §4.4): every app the key reaches, read only. Counts and states, never an
/// email address. A run file goes beside the record named with --record.
func lookAll(_ m: StartChecks.Manifest, _ args: [String]) throws {
    let r = try recordInput(args)
    let (signer, _) = try readKey()
    let api = API(signer, appID: nil)  // no record's app: nothing is bound, so no write could pass the list
    var lines: [String] = []
    func say(_ s: String) { Term.say(s); lines.append(s) }
    func count(_ path: String) -> String { (try? api.all(path).count).map(String.init) ?? "can't see" }
    say("Users: \(count("/v1/users?limit=200")); pending invitations: \(count("/v1/userInvitations?limit=200"))")
    let apps = (try? api.all("/v1/apps?limit=200")) ?? []
    say("Apps the key reaches: \(apps.count)" + (apps.isEmpty ? " (can't list apps)" : ""))
    for app in apps {
        guard let id = app["id"] as? String else { continue }
        let name = ((app["attributes"] as? [String: Any])?["name"] as? String) ?? ""
        let versions = (try? api.all("/v1/apps/\(Apple.q(id))/appStoreVersions?limit=20")) ?? []
        let states = versions.map(Apple.state).joined(separator: ", ")
        var editableTexts = "none"
        if let v = versions.first(where: { Apple.editableVersion.contains(Apple.state(of: $0)) }), let vid = v["id"] as? String {
            editableTexts = count("/v1/appStoreVersions/\(vid)/appStoreVersionLocalizations?limit=50") + " languages"
        }
        let subs = ((try? api.all("/v1/reviewSubmissions?filter[app]=\(Apple.q(id))&limit=50")) ?? [])
            .map { ($0["attributes"] as? [String: Any])?["state"] as? String ?? "?" }
        let groups = (try? api.all("/v1/apps/\(Apple.q(id))/betaGroups?limit=200")) ?? []
        let publicLinks = groups.filter { ($0["attributes"] as? [String: Any])?["publicLinkEnabled"] as? Bool == true }.count
        let prices = count("/v1/apps/\(Apple.q(id))/appPriceSchedule/manualPrices?limit=200")
        let availability = (try? api.call("GET", "/v2/appAvailabilities/\(Apple.q(id))")) != nil ? "read" : "can't see"
        say("\(id) \(shown(name)) \(m.apps[id] != nil ? "(on the list)" : "(not on the list)"): versions [\(states)]; editable texts: \(editableTexts); review submissions [\(subs.joined(separator: ", "))]; manual prices: \(prices); availability: \(availability); purchases: \(count("/v1/apps/\(Apple.q(id))/inAppPurchasesV2?limit=200")); beta groups: \(groups.count), public links on: \(publicLinks)")
    }
    let dir = (r.path as NSString).deletingLastPathComponent
    let path = dir + "/sent-\(nowStamp())-look-all-apps.md"
    let text = "# store-send look --all-apps, \(nowStamp())\n\n" + lines.map { "- " + $0 }.joined(separator: "\n") + "\n"
    do { try writeNewFile(path, Data(text.utf8)); Term.say("Run file: \(path)") } catch {
        Term.say("WARNING: the run file couldn't be written at \(path)")
    }
}

func submit(_ args: [String]) throws {
    // Before anything else, the key included: store-send never submits for review.
    guard args.contains("--stop-before-review") else {
        throw stop("submit", "store-send fills in and stops; Owner chooses the build and clicks Submit in App Store Connect. Run it with --stop-before-review; nothing was read or sent")
    }
    let m = try startChecks(needCheck: true)
    let r = try recordInput(args)
    // Gate 4: the strict check on the record's exact bytes (includes gate 9, the Sending row).
    let pre = try Check.run(record: r.bytes, path: r.path, root: r.root, liveState: nil, command: "submit")
    guard pre.status == 0, let s = pre.set else { Term.say(shownLines(pre.report)); throw stop("gate 4 (check)", "the strict check didn't pass") }
    try appAllowed(s, m, root: r.root)
    let shots = try screenshotBytes(s, root: r.root)
    Term.say("Send code \(s.shortCode): compare it with the code in your report.")
    // Gate 5.
    let (signer, _) = try readKey()
    let api = API(signer, appID: s.appID)
    var log: [String] = []
    var st = AppleState()
    var changes: [Change] = []
    do {
        // Gate 6: Apple's live state, and the check again with it.
        st = try Apple.read(api, s)
        let post = try Check.run(record: r.bytes, path: r.path, root: r.root, liveState: st.liveState, command: "submit")
        guard post.status == 0, let s2 = post.set, s2.bytes == s.bytes else {
            Term.say(shownLines(post.report))
            throw stop("gate 6 (check with Apple's state)", "the check doesn't pass with App Store Connect's state")
        }
        // Gate 7.
        if st.versionID != nil && !Apple.editableVersion.contains(st.versionState) {
            throw stop("gate 7 (state)", "version \(s.version) is \(shown(st.versionState, max: 40)): App Store Connect won't take changes to it")
        }
        if !st.openSubmissions.isEmpty {
            throw stop("gate 7 (state)", "the app already has a submission in review or waiting (\(shown(st.openSubmissions.joined(separator: ", "), max: 200)))")
        }
        if st.infoID == nil && st.versionID != nil { throw stop("gate 7 (state)", "App Store Connect has no editable app information") }
        if st.wantedBuildState != "VALID" { throw stop("gate 7 (state)", "build \(s.build) isn't processed in App Store Connect yet") }
        // Gate 10: every change, then the typed version.
        changes = Changes.list(s, st)
        Term.say("\n\(shown(st.appName)) (\(s.appID)) \(s.version) (\(s.build)), send code \(s.shortCode)")
        Term.say(changes.isEmpty ? "No changes: App Store Connect already matches." : "Changes, old → new:")
        for c in changes { Changes.show(c).forEach(Term.say) }
        Term.say("Then it stops: it never chooses the build and never submits.")
        Term.say(Changes.buildLine(s))
        guard Term.ask("Type the version (\(s.version)) to send, anything else to stop: ") == s.version else {
            throw stop("gate 10 (your yes)", "not confirmed; nothing was written")
        }
        log.append("Owner typed the version")
        st = try Writer.apply(api, s, st, shots: shots, log: &log)
        let diff = Writer.differences(s, st)
        if !diff.isEmpty {
            Term.say("Read-back differs:")
            diff.flatMap(Changes.show).forEach(Term.say)
            throw stop("read-back", "App Store Connect doesn't hold exactly the send set; nothing was submitted")
        }
        let result = "filled in, read back, stopped before review"
        runFile(record: r.path, command: "submit", set: s, state: st, changes: changes, log: log, apiLog: api.log, result: result)
        let after = try Check.run(record: r.bytes, path: r.path, root: r.root, liveState: (try Apple.read(api, s)).liveState, command: "look")
        Term.say("Done: \(result). The check after: " + (after.status == 0 ? "pass" : "see the report"))
        if after.status != 0 { Term.say(shownLines(after.report)) }
        Term.say(Changes.buildLine(s))
    } catch let e as AppleError {
        let after = try? Apple.read(api, s)
        runFile(record: r.path, command: "submit", set: s, state: after, changes: changes, log: log, apiLog: api.log,
                result: "stopped: Apple refused: \(e.shownText)")
        throw stop("Apple", "refused a change: \(e.shownText). Nothing more was sent and nothing was submitted.")
    } catch let e as Stop {
        if !log.isEmpty || e.gate == "read-back" {
            runFile(record: r.path, command: "submit", set: s, state: try? Apple.read(api, s), changes: changes, log: log,
                    apiLog: api.log, result: e.description)
        }
        throw e
    }
}

/// Removes the download folder and everything in it, subfolders and a browser's .download bundle included. FileManager
/// removes a link itself, never what it points to. Run on every way out of setup.
func removeDownloadFolder(_ folder: String) {
    try? FileManager.default.removeItem(atPath: folder)
    if FileManager.default.fileExists(atPath: folder) {
        Term.err("WARNING: \(folder) couldn't be deleted: delete it by hand now")
    }
}

/// While the downloaded key may be in its folder, Control-C, a closed window or a kill (TERM) still delete it. (A
/// SIGKILL can't be caught; the folder is then a private 0700 folder under /private/tmp, cleared at restart.)
/// Whether setup has stored the key yet (read by the signal handler).
final class StoredFlag {
    private let lock = NSLock()
    private var v = false
    var value: Bool {
        get { lock.lock(); defer { lock.unlock() }; return v }
        set { lock.lock(); v = newValue; lock.unlock() }
    }
}

final class CleanupOnSignal {
    private var sources: [DispatchSourceSignal] = []
    private let signals: [Int32] = [SIGINT, SIGTERM, SIGHUP]

    init(_ action: @escaping () -> Void) {
        for sig in signals {
            signal(sig, SIG_IGN)
            let src = DispatchSource.makeSignalSource(signal: sig, queue: .global())
            src.setEventHandler {
                action()
                Term.err("STOPPED at setup: interrupted; the downloaded file and its folder are deleted and no key is stored. If you made the key, revoke it now in App Store Connect: your profile (the name at the top right) → Individual API Key")
                exit(128 + sig)
            }
            src.resume()
            sources.append(src)
        }
    }

    func end() {
        sources.forEach { $0.cancel() }
        sources = []
        for sig in signals { signal(sig, SIG_DFL) }
    }
}

func setup(_ args: [String]) throws {
    let m = try startChecks(needCheck: false)
    let r = try recordInput(args)
    let pre = try Check.run(record: r.bytes, path: r.path, root: r.root, liveState: nil, command: "look")
    guard let s = pre.set else { throw stop("setup", "the check gave no send set to read the app from") }
    try appAllowed(s, m, root: r.root)
    // The keychain first, before any download (security review of 29 Nov 2026, fix 4): made, locked, unlocked at
    // Apple's prompt, and refused if it already holds a key.
    try Keychain.create(Config.keychainPath)
    let kc = try Keychain.lockThenUnlock(Config.keychainPath)
    defer { Keychain.lock(kc) }
    if !Keychain.names(kc).isEmpty {
        throw stop("setup", "store-send's keychain already holds a key: delete the keychain first, then set up again")
    }
    // The folder for the download: new, 0700, under /private/tmp, which no sync service covers.
    var template = Array("/private/tmp/store-send-setup.XXXXXX".utf8CString)
    guard let made = mkdtemp(&template) else { throw stop("setup", "can't make the download folder") }
    let folder = String(cString: made)
    // From here on, every way out deletes the downloaded file and the folder, and stores nothing unless the key passed.
    let stored = StoredFlag()
    let onSignal = CleanupOnSignal {
        removeDownloadFolder(folder)
        if stored.value { _ = Keychain.delete(kc, name: "A") }
        Keychain.lock(kc)
    }
    defer { removeDownloadFolder(folder); onSignal.end() }
    chmod(folder, 0o700)
    let real = realPath(folder) ?? ""
    // A fresh 0700 folder in /private/tmp: outside the home folder, so outside the folders Google Drive, Dropbox and
    // iCloud Desktop & Documents sync by default. Whether a sync service was set to cover /private/tmp can't be read
    // here; Owner's check of Drive's Bin afterwards covers that.
    var fst = stat()
    guard real.hasPrefix("/private/tmp/store-send-setup."), lstat(real, &fst) == 0, fst.st_uid == getuid(),
          fst.st_mode & 0o777 == 0o700 else {
        throw stop("setup", "the download folder isn't a fresh private folder in /private/tmp")
    }
    Term.say("""
    1. In App Store Connect, signed in as the store-send user: the name at the top right → Profile → Individual API
       Key → Generate API Key (an individual key; never a team key).
    2. Set your browser to ask where to save. Click Download API Key and save the file into:
       \(folder)
    """)
    guard let keyID = Term.ask("3. The key's Key ID: "), keyID.range(of: "^(?:[A-Z0-9]{10}|[A-Z0-9]{12})$", options: .regularExpression) != nil else {
        throw stop("setup", "that doesn't look like a Key ID (10 or 12 capitals and digits); the folder is deleted: revoke that key and make a new one")
    }
    _ = Term.ask("4. Press Return once the file is saved in that folder. ")
    let files = (try? FileManager.default.contentsOfDirectory(atPath: folder)) ?? []
    // Apple names a team key AuthKey_<Key ID>.p8; an individual key's file name is not checked against Apple yet,
    // so take the one .p8 file that names this Key ID.
    guard files.count == 1, let expected = files.first, expected.hasSuffix(".p8"), expected.contains(keyID),
          !expected.hasPrefix("."), !expected.contains("/") else {
        throw stop("setup", "the folder should hold exactly one file, Apple's for that Key ID; the folder is deleted: revoke that key and make a new one")
    }
    let file = folder + "/" + expected
    var st = stat()
    guard lstat(file, &st) == 0, st.st_mode & S_IFMT == S_IFREG, st.st_size < 8192,
          let pemData = FileManager.default.contents(atPath: file), let pem = String(data: pemData, encoding: .utf8) else {
        throw stop("setup", "the saved file can't be read; it is deleted: revoke that key and make a new one")
    }
    let payload = KeyPayload(key_id: keyID, pem: pem)
    let signer = try Signer(payload)  // a P-256 key, or it stops here
    removeDownloadFolder(folder)
    Term.say("The downloaded file is deleted. Checking the key with App Store Connect before storing it...")
    // Fails closed (security reviews of 29 Nov 2026): with the key in memory only, the record's app must answer 200
    // and each signing call 403. Anything else, a network stop or an interruption included, stores nothing.
    let api = API(signer, appID: s.appID)
    var appStatus = "200"
    do { _ = try Apple.app(api, s.appID) } catch let e as Stop { appStatus = e.why } catch { appStatus = "failed" }
    var probes: [(String, String)] = []
    for (name, path) in [("Certificates", "/v1/certificates?limit=1"), ("Bundle IDs", "/v1/bundleIds?limit=1"),
                         ("Profiles", "/v1/profiles?limit=1")] {
        var status = "no answer"
        do { try api.call("GET", path); status = "HTTP 200" } catch let e as AppleError { status = "HTTP \(e.status)" } catch let e as Stop {
            status = shown(e.why, max: 120)
        } catch { status = "failed" }
        probes.append((name, status))
    }
    Term.say("App check: \(appStatus). " + probes.map { "\($0.0) call: \($0.1)." }.joined(separator: " "))
    let safe = appStatus == "200" && probes.allSatisfy { $0.1 == "HTTP 403" }
    if !safe {
        throw stop("setup", "this key isn't safe for store-send or can't reach the app (each signing call must answer HTTP 403, the app 200); nothing is stored. Revoke the key now in App Store Connect: your profile (the name at the top right) → Individual API Key")
    }
    stored.value = true
    try Keychain.add(kc, name: "A", payload: payload, trusting: nil)
    guard let (_, back) = try? Keychain.readKey(kc), back.key_id == keyID else {
        _ = Keychain.delete(kc, name: "A")
        stored.value = false
        throw stop("setup", "the stored key doesn't read back; it is deleted: revoke that key and make a new one")
    }
    onSignal.end()
    Term.say("Stored in store-send's keychain.")
    Term.say("Now check Google Drive's Bin and computer backups on the website for the .p8 file you downloaded (its name contains the Key ID); if a copy reached any cloud, revoke and remake the key at once.")
}

/// install.sh only: the old tool, at its own path, adds the other item name trusting the staged new copy.
func rebind(_ args: [String]) throws {
    _ = try startChecks(needCheck: false)
    guard let staged = argValue("--to", args), staged.hasPrefix("/") else { throw stop("rebind", "--to <staged copy>") }
    #if !STANDIN
    guard staged == Config.installDir + "/.staging/store-send" else { throw stop("rebind", "only the install's staged copy") }
    try StartChecks.rootOwnedChain(staged, what: "staged copy")
    #endif
    let kc = try Keychain.lockThenUnlock(Config.keychainPath)
    defer { Keychain.lock(kc) }
    let (name, payload) = try Keychain.readKey(kc)
    let other = name == "A" ? "B" : "A"
    if Keychain.names(kc).contains(other) {
        // A leftover from a run that was cut short: made from this path, so this tool may delete it.
        let d = Keychain.delete(kc, name: other)
        if d != errSecSuccess { throw stop("rebind", "a leftover item \(other) couldn't be deleted (\(d)); nothing changed") }
    }
    try Keychain.add(kc, name: other, payload: payload, trusting: staged)
    // The staged copy reads its item (no window, interaction off), while the keychain is still open.
    var env = Run.fixedEnv
    #if STANDIN
    for (k, v) in ProcessInfo.processInfo.environment where k.hasPrefix("STORE_SEND_") { env[k] = v }
    #endif
    let v = try runProgram(staged, ["verify-key"], env: env)
    guard v.status == 0 else {
        _ = Keychain.delete(kc, name: other)
        throw stop("rebind", "the staged copy couldn't read its item; the old item is kept")
    }
    // Only now the old item goes (this tool can delete it: it was made from this path).
    let s = Keychain.delete(kc, name: name)
    guard s == errSecSuccess else { throw stop("rebind", "the old item couldn't be deleted (\(s)); run the install again") }
    Term.say("rebind: item \(other) now trusts the staged copy; item \(name) deleted")
}

/// install.sh only (run by rebind): the staged copy reads its one item, with no window.
func verifyKey(_ args: [String]) throws {
    try StartChecks.environment()
    try StartChecks.hardened()
    SecKeychainSetUserInteractionAllowed(false)
    // --unlock: run on its own by install.sh (an interrupted install); it unlocks at Apple's prompt and locks again.
    let kc: SecKeychain
    if args.contains("--unlock") {
        // Exit 3 when the keychain wasn't unlocked (a mistyped passphrase): install.sh then keeps the stage, which
        // may hold the only reader of the key. Only "reads N items" is exit 4.
        do { kc = try Keychain.lockThenUnlock(Config.keychainPath) } catch let e as Stop { Term.err(e.description); exit(3) }
    } else {
        kc = try Keychain.open(Config.keychainPath)
    }
    defer { if args.contains("--unlock") { Keychain.lock(kc) } }
    var readable: [String] = []
    for n in Config.itemNames where Keychain.read(kc, n) != nil { readable.append(n) }
    guard readable.count == 1 else {
        // Exit 4 only for this: install.sh deletes a stage only when its copy surely holds no key; any other failure
        // (a start check, the unlock, a crash) keeps the stage.
        Term.err("STOPPED at verify-key: the staged copy reads \(readable.count) items, not one")
        if args.contains("--unlock") { Keychain.lock(kc) }
        exit(4)
    }
    Term.say("verify-key: the staged copy reads item \(readable[0])")
}

#if STANDIN
/// Test build only (never installed: install.sh refuses a binary holding this build's markers). Reads the record's app
/// as submit does, then sends each request in STORE_SEND_TEST_PROBES through the real API.call, so the tests can show
/// the write list refusing a request before it leaves the tool. It adds nothing to the list and skips none of it.
func standinWriteProbe(_ args: [String]) throws {
    _ = try startChecks(needCheck: false)
    let r = try recordInput(args)
    let pre = try Check.run(record: r.bytes, path: r.path, root: r.root, liveState: nil, command: "look")
    guard let s = pre.set else { throw stop("probe", "the check gave no send set") }
    let (signer, _) = try readKey()
    let api = API(signer, appID: s.appID)
    let st = try Apple.read(api, s)
    guard let file = ProcessInfo.processInfo.environment["STORE_SEND_TEST_PROBES"],
          let data = FileManager.default.contents(atPath: file) else { throw stop("probe", "no probe file") }
    let fill = ["{vid}": st.versionID ?? "", "{loc}": st.versionLocs.values.first?.id ?? "", "{info}": st.infoID ?? "",
                "{lib}": st.libraryID ?? "", "{app}": s.appID, "{build}": st.wantedBuildID ?? ""]
    var text = String(decoding: data, as: UTF8.self)
    for (k, v) in fill { text = text.replacingOccurrences(of: k, with: v) }
    guard let probes = (try? JSONSerialization.jsonObject(with: Data(text.utf8))) as? [[String: Any]] else {
        throw stop("probe", "the probe file isn't a list")
    }
    for (i, q) in probes.enumerated() {
        let method = q["method"] as? String ?? "", path = q["path"] as? String ?? ""
        do {
            try api.call(method, path, body: q["body"] as? [String: Any])
            Term.say("probe \(i): sent")
        } catch let e as Stop {
            Term.say("probe \(i): refused: \(e.why)")
        } catch let e as AppleError {
            Term.say("probe \(i): Apple answered HTTP \(e.status)")
        }
    }
}
#endif

let args = Array(CommandLine.arguments.dropFirst())
do {
    switch args.first {
    case "setup": try setup(args)
    case "look": try look(args)
    case "submit": try submit(args)
    case "rebind": try rebind(args)
    case "verify-key": try verifyKey(args)
    #if STANDIN
    case "standin-write-probe": try standinWriteProbe(args)
    #endif
    default: Term.err(usage); exit(2)
    }
} catch let e as Stop {
    Term.err(e.description)
    exit(1)
} catch let e as AppleError {
    Term.err("STOPPED: Apple refused: \(e.shownText)")
    exit(1)
} catch {
    Term.err("STOPPED: \(shown(String(describing: error), max: 300))")
    exit(1)
}
