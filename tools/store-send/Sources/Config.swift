// store-send: sends a checked App Store submission record to App Store Connect after Owner's yes.
// Plan: /Users/you/Summercloude/Exploration/studio-v6/store-sending/DETAILS.md and BUILD.md.
// Approved by Owner, 21 Nov 2026: "both yes". Pass 1: setup, look, look --all-apps, submit --stop-before-review.
// From 29 Nov 2026 (studio-v7/store-sending/PLAN-individual-key.md): an individual key only, the write list, and
// never the build or the submit, which stay Owner's in App Store Connect.
//
// Fixed places. The production build has no way to change them. A test build (compiled with -D STANDIN, never
// installed: install.sh refuses a binary holding its marker) reads a few of them from the environment and talks only
// to 127.0.0.1.

import Foundation

enum Config {
    static let installDir = "/usr/local/libexec/summercloude"
    static let python = "/Library/Developer/CommandLineTools/Library/Frameworks/Python3.framework/Versions/3.9/bin/python3"
    static let git = "/Library/Developer/CommandLineTools/usr/bin/git"  // the check reads what Owner decided with it
    static let repoCheck = "/Users/you/Summercloude/claude-agents/tools/submission_check.py"
    static let apiHost = "api.appstoreconnect.apple.com"
    // Upload addresses come from Apple's reservation answers; they are accepted only over https on Apple's
    // blob-storage hosts, as Apple's documented examples show them ("https://store-030.blobstore.apple.com/...").
    static let uploadHostSuffix = ".blobstore.apple.com"
    static let tokenLifetime: TimeInterval = 120  // Apple: "an appropriate lifetime ... for a one-off request is two minutes"
    static let keychainLockSeconds: UInt32 = 300  // the vault's own setting (PasswordManager scripts/move, timeout=300s)
    static let itemService = "store-send App Store Connect key"
    static let itemNames = ["A", "B"]
    static let sendCodeShown = 16  // 64 bits (security review, DETAILS §3 gate 10)
    // Environment names the tool accepts at start (DETAILS §5). The final list is settled from Owner's real Terminal
    // before first use (BUILD.md); dangerous names are refused whatever the list holds.
    static let allowedEnv: Set<String> = [
        "PATH", "HOME", "USER", "LOGNAME", "SHELL", "TERM", "TERM_PROGRAM", "TERM_PROGRAM_VERSION", "TERM_SESSION_ID",
        "LANG", "LC_ALL", "LC_CTYPE", "TZ", "TMPDIR", "PWD", "OLDPWD", "SHLVL", "_", "COLORTERM", "SSH_AUTH_SOCK",
        "__CFBundleIdentifier", "XPC_FLAGS", "XPC_SERVICE_NAME", "__CF_USER_TEXT_ENCODING", "COMMAND_MODE",
        "LaunchInstanceID", "SECURITYSESSIONID", "TERMINFO", "INFOPATH", "MANPATH", "HOMEBREW_PREFIX",
        "HOMEBREW_CELLAR", "HOMEBREW_REPOSITORY",
        // set by sudo when install.sh runs the old copy as Owner for the re-bind
        "SUDO_USER", "SUDO_UID", "SUDO_GID", "SUDO_COMMAND", "SUDO_HOME", "MAIL",
    ]
    static let refusedEnvPrefixes = ["DYLD_", "CFNETWORK_", "MallocStackLogging", "NSZombie", "OBJC_"]
    static let refusedEnv: Set<String> = [
        "DEVELOPER_DIR", "http_proxy", "https_proxy", "HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "all_proxy",
        "SSL_CERT_FILE", "SSL_CERT_DIR", "REQUESTS_CA_BUNDLE", "CURL_CA_BUNDLE", "PYTHONPATH", "PYTHONHOME",
        "PYTHONSTARTUP", "SDKROOT", "TOOLCHAINS",
    ]

    static var home: String {
        // From the password database, never the environment.
        if let pw = getpwuid(getuid()), let dir = pw.pointee.pw_dir { return String(cString: dir) }
        return NSHomeDirectory()
    }

    #if STANDIN
    static let isTestBuild = true
    static var apiBase: String {
        let port = ProcessInfo.processInfo.environment["STORE_SEND_STANDIN_PORT"] ?? "0"
        guard let p = Int(port), p > 0, p < 65536 else { return "http://127.0.0.1:1" }
        return "http://127.0.0.1:\(p)"
    }
    static var keychainPath: String { ProcessInfo.processInfo.environment["STORE_SEND_TEST_KEYCHAIN"] ?? "/nonexistent" }
    static var manifestPath: String { ProcessInfo.processInfo.environment["STORE_SEND_TEST_MANIFEST"] ?? "/nonexistent" }
    static var installedCheck: String { ProcessInfo.processInfo.environment["STORE_SEND_TEST_CHECK"] ?? "/nonexistent" }
    static var testRepoCheck: String { ProcessInfo.processInfo.environment["STORE_SEND_TEST_REPO_CHECK"] ?? "/nonexistent" }
    static var testCheckArgs: [String] {
        (ProcessInfo.processInfo.environment["STORE_SEND_TEST_CHECK_ARGS"] ?? "").split(separator: " ").map(String.init)
    }
    #else
    static let isTestBuild = false
    static let apiBase = "https://" + apiHost
    static var keychainPath: String { home + "/Library/Keychains/store-send.keychain-db" }
    static let manifestPath = installDir + "/manifest.json"
    static let installedCheck = installDir + "/submission_check.py"
    #endif
}
