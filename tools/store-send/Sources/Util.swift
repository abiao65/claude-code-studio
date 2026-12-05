import CryptoKit
import Foundation

struct Stop: Error, CustomStringConvertible {
    let gate: String
    let why: String
    var description: String { "STOPPED at \(gate): \(why)" }
}

func stop(_ gate: String, _ why: String) -> Stop { Stop(gate: gate, why: why) }

func sha256Hex(_ data: Data) -> String { SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined() }

/// Text from a record or from Apple, made safe to show in a terminal: every control character, escape, direction mark
/// and other invisible format character is shown as \u{…}, so nothing can redraw what Owner reads.
func shown(_ s: String, max: Int = 400) -> String {
    var out = ""
    for scalar in s.unicodeScalars {
        let v = scalar.value
        let invisible = v < 0x20 || (v >= 0x7f && v <= 0x9f) || v == 0x061c || (v >= 0x200b && v <= 0x200f)
            || (v >= 0x2028 && v <= 0x202e) || (v >= 0x2060 && v <= 0x206f) || v == 0xfeff || v == 0xad || v == 0x34f
            || v == 0x115f || v == 0x1160 || v == 0x17b4 || v == 0x17b5 || (v >= 0x180b && v <= 0x180e) || v == 0x3164
            || (v >= 0xfe00 && v <= 0xfe0f) || v == 0xffa0 || (v >= 0xe0000 && v <= 0xe0fff)
        if scalar == "\n" { out += "⏎ " }
        else if invisible { out += String(format: "\\u{%04x}", v) }
        else { out.unicodeScalars.append(scalar) }
        if out.count >= max { return out + "…" }
    }
    return out
}

/// A report of several lines, each made safe to show, its line breaks kept.
func shownLines(_ s: String, max: Int = 400) -> String {
    let lines = s.split(separator: "\n", omittingEmptySubsequences: false)
    return lines.prefix(400).map { shown(String($0), max: max) }.joined(separator: "\n")
        + (lines.count > 400 ? "\n… \(lines.count - 400) more lines" : "")
}

enum Term {
    static func say(_ s: String) {
        FileHandle.standardOutput.write((s + "\n").data(using: .utf8)!)
    }
    static func err(_ s: String) {
        FileHandle.standardError.write((s + "\n").data(using: .utf8)!)
    }
    static var isTerminal: Bool { isatty(0) == 1 && isatty(1) == 1 }

    /// One line typed at the terminal, read from /dev/tty (not from input that could be piped in).
    static func ask(_ prompt: String) -> String? {
        FileHandle.standardOutput.write(prompt.data(using: .utf8)!)
        guard let tty = FileHandle(forReadingAtPath: "/dev/tty") else { return nil }
        defer { try? tty.close() }
        var bytes = Data()
        while true {
            let b = tty.readData(ofLength: 1)
            if b.isEmpty || b == Data([0x0a]) || b == Data([0x0d]) { break }
            bytes.append(b)
            if bytes.count > 200 { break }
        }
        return String(data: bytes, encoding: .utf8)?.trimmingCharacters(in: .whitespaces)
    }
}

/// Runs a program by absolute path with an argument list and a fixed environment; no shell.
struct Run {
    let status: Int32
    let out: Data
    let err: Data
}

func runProgram(_ path: String, _ args: [String], input: Data? = nil, env: [String: String] = Run.fixedEnv,
                inheritTerminal: Bool = false, cwd: String? = nil) throws -> Run {
    let p = Process()
    p.executableURL = URL(fileURLWithPath: path)
    p.arguments = args
    p.environment = env
    if let cwd { p.currentDirectoryURL = URL(fileURLWithPath: cwd) }
    let outPipe = Pipe(), errPipe = Pipe()
    if inheritTerminal {
        p.standardInput = FileHandle.standardInput
        p.standardOutput = FileHandle.standardOutput
        p.standardError = FileHandle.standardError
    } else {
        let inPipe = Pipe()
        p.standardInput = inPipe
        p.standardOutput = outPipe
        p.standardError = errPipe
        try p.run()
        if let input { inPipe.fileHandleForWriting.write(input) }
        try? inPipe.fileHandleForWriting.close()
        var out = Data(), err = Data()
        let group = DispatchGroup()
        group.enter()
        DispatchQueue.global().async { out = outPipe.fileHandleForReading.readDataToEndOfFile(); group.leave() }
        group.enter()
        DispatchQueue.global().async { err = errPipe.fileHandleForReading.readDataToEndOfFile(); group.leave() }
        p.waitUntilExit()
        group.wait()
        return Run(status: p.terminationStatus, out: out, err: err)
    }
    try p.run()
    p.waitUntilExit()
    return Run(status: p.terminationStatus, out: Data(), err: Data())
}

/// Runs a program on this terminal (same session, same controlling terminal, same process group), so Apple's own
/// prompt reads from it. Foundation's Process can't promise that; posix_spawn with no flags does.
func runOnTerminal(_ path: String, _ args: [String], env: [String: String] = Run.fixedEnv) -> Int32 {
    var pid: pid_t = 0
    let argv: [UnsafeMutablePointer<CChar>?] = ([path] + args).map { strdup($0) } + [nil]
    let envp: [UnsafeMutablePointer<CChar>?] = env.map { strdup("\($0.key)=\($0.value)") } + [nil]
    defer {
        argv.forEach { free($0) }
        envp.forEach { free($0) }
    }
    guard posix_spawn(&pid, path, nil, nil, argv, envp) == 0 else { return -1 }
    var status: Int32 = 0
    while waitpid(pid, &status, 0) < 0 && errno == EINTR {}
    return (status & 0x7f) == 0 ? (status >> 8) & 0xff : -1
}

/// The real path of a file or folder (realpath(3); NSString's resolver drops /private from /private/tmp).
func realPath(_ p: String) -> String? {
    guard let r = realpath(p, nil) else { return nil }
    defer { free(r) }
    return String(cString: r)
}

extension Run {
    static var fixedEnv: [String: String] {
        ["PATH": "/usr/bin:/bin", "LANG": "en_US.UTF-8", "TZ": "Asia/Singapore", "HOME": Config.home]
    }
}

/// Writes a new file that must not exist yet and must not be a link (O_CREAT|O_EXCL|O_NOFOLLOW), mode 0644.
func writeNewFile(_ path: String, _ data: Data) throws {
    let fd = open(path, O_WRONLY | O_CREAT | O_EXCL | O_NOFOLLOW, 0o644)
    if fd < 0 { throw stop("run file", "can't create \(path) (it exists, or is a link)") }
    defer { close(fd) }
    _ = data.withUnsafeBytes { write(fd, $0.baseAddress, data.count) }
}

func today() -> String {
    let f = DateFormatter()
    f.calendar = Calendar(identifier: .gregorian)
    f.locale = Locale(identifier: "en_US_POSIX")
    f.timeZone = TimeZone(identifier: "Asia/Singapore")
    f.dateFormat = "yyyy-MM-dd"
    return f.string(from: Date())
}

func nowStamp() -> String {
    let f = DateFormatter()
    f.calendar = Calendar(identifier: .gregorian)
    f.locale = Locale(identifier: "en_US_POSIX")
    f.timeZone = TimeZone(identifier: "Asia/Singapore")
    f.dateFormat = "yyyy-MM-dd-HHmmss"
    return f.string(from: Date())
}

/// The repository root holding a record: the nearest folder above it with a .git entry.
func repoRoot(of path: String) -> String? {
    var dir = (path as NSString).deletingLastPathComponent
    while dir != "/" && !dir.isEmpty {
        if FileManager.default.fileExists(atPath: dir + "/.git") { return dir }
        dir = (dir as NSString).deletingLastPathComponent
    }
    return nil
}
