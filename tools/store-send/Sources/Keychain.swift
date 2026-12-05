import Foundation
import Security

/// The tool's own keychain file (DETAILS §4.3, BUILD.md). The passphrase is typed only at Apple's own prompt
/// (/usr/bin/security, in the user's terminal); the key is read in this process and the keychain is locked again.
/// An individual key: its Key ID and the private key. issuer_id stays optional only so that an old team-key item still
/// decodes and can be refused by name; setup never stores one (an individual key has no issuer).
struct KeyPayload: Codable {
    let key_id: String
    var issuer_id: String? = nil
    let pem: String
}

enum Keychain {
    static let security = "/usr/bin/security"

    /// A regular file owned by the user, not a link (a link would turn the prompt into an unlock of another keychain).
    static func checkFile(_ path: String) throws {
        var st = stat()
        if lstat(path, &st) != 0 { throw stop("gate 5 (keychain)", "the tool's keychain doesn't exist yet: run store-send setup") }
        if st.st_mode & S_IFMT != S_IFREG { throw stop("gate 5 (keychain)", "the keychain path isn't a plain file") }
        if st.st_uid != getuid() { throw stop("gate 5 (keychain)", "the keychain file isn't yours") }
    }

    static func open(_ path: String) throws -> SecKeychain {
        var kc: SecKeychain?
        let s = SecKeychainOpen(path, &kc)
        guard s == errSecSuccess, let kc else { throw stop("gate 5 (keychain)", "can't open the keychain (\(s))") }
        return kc
    }

    static func isUnlocked(_ kc: SecKeychain) -> Bool {
        var status: SecKeychainStatus = 0
        guard SecKeychainGetStatus(kc, &status) == errSecSuccess else { return false }
        return status & UInt32(kSecUnlockStateStatus) != 0
    }

    static func lock(_ kc: SecKeychain) { SecKeychainLock(kc) }

    /// Gate 5: lock, confirm locked, then unlock at Apple's prompt in this terminal, then check the lock settings.
    static func lockThenUnlock(_ path: String) throws -> SecKeychain {
        try checkFile(path)
        SecKeychainSetUserInteractionAllowed(false)
        let kc = try open(path)
        lock(kc)
        if isUnlocked(kc) { throw stop("gate 5 (keychain)", "the keychain won't lock") }
        Term.say("Your keychain passphrase for store-send (Apple's own prompt; it never reaches this tool):")
        let status = runOnTerminal(security, ["unlock-keychain", path])
        if status != 0 || !isUnlocked(kc) { throw stop("gate 5 (keychain)", "the keychain wasn't unlocked") }
        var settings = SecKeychainSettings(version: UInt32(SEC_KEYCHAIN_SETTINGS_VERS1), lockOnSleep: DarwinBoolean(false),
                                           useLockInterval: DarwinBoolean(false), lockInterval: 0)
        let s = SecKeychainCopySettings(kc, &settings)
        if s != errSecSuccess || !settings.lockOnSleep.boolValue || settings.lockInterval != Config.keychainLockSeconds {
            lock(kc)
            throw stop("gate 5 (keychain)", "the keychain's lock settings changed (lock on sleep, \(Config.keychainLockSeconds) s): run store-send setup again")
        }
        return kc
    }

    static func names(_ kc: SecKeychain) -> [String] {
        let q: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: Config.itemService,
            kSecMatchSearchList as String: [kc], kSecReturnAttributes as String: true,
            kSecMatchLimit as String: kSecMatchLimitAll,
        ]
        var out: CFTypeRef?
        guard SecItemCopyMatching(q as CFDictionary, &out) == errSecSuccess else { return [] }
        return ((out as? [[String: Any]]) ?? []).compactMap { $0[kSecAttrAccount as String] as? String }.sorted()
    }

    static func read(_ kc: SecKeychain, _ name: String) -> Data? {
        let q: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: Config.itemService,
            kSecAttrAccount as String: name, kSecMatchSearchList as String: [kc],
            kSecReturnData as String: true, kSecMatchLimit as String: kSecMatchLimitOne,
        ]
        var out: CFTypeRef?
        guard SecItemCopyMatching(q as CFDictionary, &out) == errSecSuccess else { return nil }
        return out as? Data
    }

    /// The one item that trusts this tool. Interaction stays off, so an item that doesn't trust it is skipped without
    /// a window. More than one readable item (a planted one, DETAILS §16.2) is refused.
    static func readKey(_ kc: SecKeychain) throws -> (String, KeyPayload) {
        SecKeychainSetUserInteractionAllowed(false)
        var found: [(String, Data)] = []
        for name in names(kc) where Config.itemNames.contains(name) {
            if let d = read(kc, name) { found.append((name, d)) }
        }
        let others = names(kc).filter { !Config.itemNames.contains($0) }
        if !others.isEmpty { throw stop("gate 5 (keychain)", "the keychain holds items the tool didn't make; it refuses") }
        if found.count > 1 { throw stop("gate 5 (keychain)", "more than one item trusts the tool; it refuses") }
        guard let (name, data) = found.first, let p = try? JSONDecoder().decode(KeyPayload.self, from: data) else {
            throw stop("gate 5 (keychain)", "no item in the keychain trusts this copy of the tool")
        }
        // A team key (any issuer_id at all, an empty one or null included) is refused before it can sign anything.
        let raw = (try? JSONSerialization.jsonObject(with: data)) as? [String: Any]
        if raw == nil || raw!.keys.contains("issuer_id") || p.issuer_id != nil {
            throw stop("gate 5 (keychain)", "the stored key is a team key: store-send takes only an individual key; delete store-send's keychain, revoke that key and run setup again")
        }
        return (name, p)
    }

    static func add(_ kc: SecKeychain, name: String, payload: KeyPayload, trusting path: String?) throws {
        SecKeychainSetUserInteractionAllowed(false)
        var app: SecTrustedApplication?
        let s1 = path == nil ? SecTrustedApplicationCreateFromPath(nil, &app) : SecTrustedApplicationCreateFromPath(path!, &app)
        guard s1 == errSecSuccess, let app else { throw stop("keychain", "can't name the trusted program (\(s1))") }
        var access: SecAccess?
        let s2 = SecAccessCreate(Config.itemService as CFString, [app] as CFArray, &access)
        guard s2 == errSecSuccess, let access else { throw stop("keychain", "can't make the access list (\(s2))") }
        let data = try JSONEncoder().encode(payload)
        let q: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: Config.itemService,
            kSecAttrAccount as String: name, kSecValueData as String: data,
            kSecUseKeychain as String: kc, kSecAttrAccess as String: access,
        ]
        let s3 = SecItemAdd(q as CFDictionary, nil)
        if s3 != errSecSuccess { throw stop("keychain", "can't store the key (\(s3))") }
    }

    static func delete(_ kc: SecKeychain, name: String) -> OSStatus {
        let q: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: Config.itemService,
            kSecAttrAccount as String: name, kSecMatchSearchList as String: [kc],
        ]
        return SecItemDelete(q as CFDictionary)
    }

    /// setup: the keychain file, made at Apple's prompt (the passphrase typed twice there), lock on sleep and 300 s.
    static func create(_ path: String) throws {
        if FileManager.default.fileExists(atPath: path) { return }
        // Creating a keychain can add it to the search list; it must stay off it (as PasswordManager's vault does).
        let before = try runProgram(security, ["list-keychains", "-d", "user"]).out
        Term.say("Choose a passphrase for store-send's own keychain (Apple's prompt; keep it in your password manager):")
        let created = runOnTerminal(security, ["create-keychain", path])
        if created != 0 { throw stop("setup", "the keychain wasn't made") }
        let after = try runProgram(security, ["list-keychains", "-d", "user"]).out
        if after != before {
            let entries = String(decoding: before, as: UTF8.self).split(separator: "\n").map {
                $0.trimmingCharacters(in: .whitespaces).trimmingCharacters(in: CharacterSet(charactersIn: "\""))
            }.filter { !$0.isEmpty }
            _ = try runProgram(security, ["list-keychains", "-d", "user", "-s"] + entries)
            if try runProgram(security, ["list-keychains", "-d", "user"]).out != before {
                throw stop("setup", "making the keychain changed your keychain search list and it couldn't be put back")
            }
        }
        let s = try runProgram(security, ["set-keychain-settings", "-l", "-u", "-t", String(Config.keychainLockSeconds), path])
        if s.status != 0 { throw stop("setup", "the keychain's lock settings weren't set") }
    }
}
