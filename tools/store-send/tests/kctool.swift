// Test helper only: throwaway keychains for store-send's tests. Never the login keychain, never the search list.
// The password comes from the environment (KC_PW, a value the test makes up); item data comes on stdin.
import Foundation
import Security

let a = CommandLine.arguments
func st(_ s: OSStatus) -> Int32 { s == errSecSuccess ? 0 : 1 }
func pw() -> String { ProcessInfo.processInfo.environment["KC_PW"] ?? "" }
func open(_ p: String) -> SecKeychain {
    var kc: SecKeychain?
    _ = SecKeychainOpen(p, &kc)
    return kc!
}
SecKeychainSetUserInteractionAllowed(false)
switch a[1] {
case "create":
    var kc: SecKeychain?
    let p = pw()
    guard SecKeychainCreate(a[2], UInt32(p.utf8.count), p, false, nil, &kc) == errSecSuccess, let kc else { exit(1) }
    let lockOnSleep = a.count > 3 ? a[3] == "1" : true
    let interval = a.count > 4 ? UInt32(a[4]) ?? 300 : 300
    var s = SecKeychainSettings(version: UInt32(SEC_KEYCHAIN_SETTINGS_VERS1), lockOnSleep: DarwinBoolean(lockOnSleep),
                                useLockInterval: DarwinBoolean(true), lockInterval: interval)
    exit(st(SecKeychainSetSettings(kc, &s)))
case "unlock":
    let p = pw()
    exit(st(SecKeychainUnlock(open(a[2]), UInt32(p.utf8.count), p, true)))
case "lock":
    exit(st(SecKeychainLock(open(a[2]))))
case "add":
    // add <keychain> <name> <trusted program path>; data on stdin
    let data = FileHandle.standardInput.readDataToEndOfFile()
    var app: SecTrustedApplication?
    guard SecTrustedApplicationCreateFromPath(a[4], &app) == errSecSuccess, let app else { exit(1) }
    var access: SecAccess?
    guard SecAccessCreate("store-send App Store Connect key" as CFString, [app] as CFArray, &access) == errSecSuccess else { exit(1) }
    let q: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: "store-send App Store Connect key",
        kSecAttrAccount as String: a[3], kSecValueData as String: data, kSecUseKeychain as String: open(a[2]),
        kSecAttrAccess as String: access!,
    ]
    exit(st(SecItemAdd(q as CFDictionary, nil)))
case "names":
    let q: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: "store-send App Store Connect key",
        kSecMatchSearchList as String: [open(a[2])], kSecReturnAttributes as String: true,
        kSecMatchLimit as String: kSecMatchLimitAll,
    ]
    var out: CFTypeRef?
    _ = SecItemCopyMatching(q as CFDictionary, &out)
    print(((out as? [[String: Any]]) ?? []).compactMap { $0[kSecAttrAccount as String] as? String }.sorted().joined(separator: ","))
case "read":
    // read <keychain> <name>: prints the status code only, never the data
    let q: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: "store-send App Store Connect key",
        kSecAttrAccount as String: a[3], kSecMatchSearchList as String: [open(a[2])], kSecReturnData as String: true,
    ]
    var out: CFTypeRef?
    print(SecItemCopyMatching(q as CFDictionary, &out))
case "delete":
    let q: [String: Any] = [
        kSecClass as String: kSecClassGenericPassword, kSecAttrService as String: "store-send App Store Connect key",
        kSecAttrAccount as String: a[3], kSecMatchSearchList as String: [open(a[2])],
    ]
    print(SecItemDelete(q as CFDictionary))
case "destroy":
    exit(st(SecKeychainDelete(open(a[2]))))
default:
    exit(2)
}
