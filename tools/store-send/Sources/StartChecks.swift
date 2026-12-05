import Foundation
import Security

/// Gates 1 to 3 (DETAILS §3, §5): checked before anything else, and before the keychain is touched.
enum StartChecks {
    struct Manifest: Decodable {
        let commit: String
        let tool_sha256: String
        let check_sha256: String
        let apps: [String: String]  // App ID to the one repository its record may come from
    }

    /// Gate 1: a real terminal. A convenience, not a defence (script(1) gives any program one); gates 5 and 10 are.
    static func terminal() throws {
        if !Term.isTerminal { throw stop("gate 1 (terminal)", "run it in Terminal yourself; it needs a real terminal") }
    }

    /// Gate 2: the hardened tool, its environment, its folders and the Python it runs the check with.
    static func environment() throws {
        let env = ProcessInfo.processInfo.environment
        for name in env.keys {
            if Config.refusedEnv.contains(name) || Config.refusedEnvPrefixes.contains(where: { name.hasPrefix($0) }) {
                throw stop("gate 2 (environment)", "the variable \(name) is set; open a new Terminal window without it")
            }
            #if STANDIN
            if name.hasPrefix("STORE_SEND_") { continue }
            #endif
            if !Config.allowedEnv.contains(name) {
                throw stop("gate 2 (environment)", "the variable \(name) isn't on the tool's list; open a new Terminal window")
            }
        }
    }

    static func hardened() throws {
        var me: SecCode?
        guard SecCodeCopySelf([], &me) == errSecSuccess, let me else { throw stop("gate 2 (signature)", "can't read its own signature") }
        var staticCode: SecStaticCode?
        guard SecCodeCopyStaticCode(me, [], &staticCode) == errSecSuccess, let staticCode else {
            throw stop("gate 2 (signature)", "can't read its own signature")
        }
        var info: CFDictionary?
        guard SecCodeCopySigningInformation(staticCode, SecCSFlags(rawValue: kSecCSDynamicInformation), &info) == errSecSuccess,
              let dict = info as? [String: Any] else { throw stop("gate 2 (signature)", "can't read its own signature") }
        let flags = (dict[kSecCodeInfoFlags as String] as? NSNumber)?.uint32Value ?? 0
        let runtime: UInt32 = 0x10000  // kSecCodeSignatureRuntime
        if flags & runtime == 0 { throw stop("gate 2 (signature)", "this copy isn't signed with hardened runtime") }
        if let ent = dict[kSecCodeInfoEntitlementsDict as String] as? [String: Any], ent["com.apple.security.get-task-allow"] != nil {
            throw stop("gate 2 (signature)", "this copy allows a debugger to attach")
        }
    }

    /// Every folder from the file up to / is owned by root and writable by no one else; the file too.
    static func rootOwnedChain(_ path: String, what: String) throws {
        var p = path
        while true {
            var st = stat()
            if lstat(p, &st) != 0 { throw stop("gate 2 (\(what))", "\(p) is missing") }
            if st.st_uid != 0 { throw stop("gate 2 (\(what))", "\(p) isn't owned by root") }
            if st.st_mode & S_IWOTH != 0 || (st.st_mode & S_IWGRP != 0 && st.st_gid != 0) {
                throw stop("gate 2 (\(what))", "\(p) can be changed by others")
            }
            if p == "/" { break }
            p = (p as NSString).deletingLastPathComponent
            if p.isEmpty { p = "/" }
        }
    }

    static func installedPlaces() throws {
        #if STANDIN
        return
        #else
        let exe = Bundle.main.executablePath ?? CommandLine.arguments[0]
        let real = realPath(exe) ?? exe
        guard real == Config.installDir + "/store-send" else {
            throw stop("gate 2 (installed copy)", "this isn't the installed copy in \(Config.installDir)")
        }
        try rootOwnedChain(real, what: "installed copy")
        try rootOwnedChain(Config.manifestPath, what: "manifest")
        try rootOwnedChain(Config.installedCheck, what: "installed check")
        // The Python, followed through its link to the real file.
        let target = realPath(Config.python) ?? Config.python
        try rootOwnedChain(Config.python, what: "Python")
        try rootOwnedChain(target, what: "Python")
        try rootOwnedChain(Config.git, what: "git")
        try rootOwnedChain(realPath(Config.git) ?? Config.git, what: "git")
        #endif
    }

    static func manifest() throws -> Manifest {
        guard let data = FileManager.default.contents(atPath: Config.manifestPath),
              let m = try? JSONDecoder().decode(Manifest.self, from: data) else {
            throw stop("gate 2 (manifest)", "the install manifest can't be read")
        }
        return m
    }

    /// Gate 3: the installed check is the one installed with the tool, and the repository's check is the same.
    static func check(_ m: Manifest) throws {
        guard let installed = FileManager.default.contents(atPath: Config.installedCheck) else {
            throw stop("gate 3 (check)", "the installed check is missing")
        }
        if sha256Hex(installed) != m.check_sha256 { throw stop("gate 3 (check)", "the installed check isn't the one installed") }
        #if STANDIN
        let repo = Config.testRepoCheck
        #else
        let repo = Config.repoCheck
        #endif
        guard let current = FileManager.default.contents(atPath: repo) else {
            throw stop("gate 3 (check)", "the repository's check can't be read")
        }
        if sha256Hex(current) != m.check_sha256 {
            throw stop("gate 3 (check)", "the repository's check has changed since the install: reinstall (your Mac password) after its review")
        }
    }
}
