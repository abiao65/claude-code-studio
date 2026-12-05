"""Tests for backup_push.py (decision 3, Owner 21 Nov 2026: "yes"). Uses throwaway repositories in the system's
temporary folder, with a local bare repository standing in for GitHub; never touches the real repositories or the
network. Run: /usr/bin/python3 -I /Users/you/Summercloude/claude-agents/tools/test_backup_push.py"""
import os, shutil, subprocess, sys, tempfile

sys.dont_write_bytecode = True
TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import backup_push as bp  # noqa: E402
import studio_guard as sg  # noqa: E402
import inspect  # noqa: E402

bp.LOG = os.path.join(tempfile.gettempdir(), "backup-push-test.log")  # keeps the real log clean
bp.SAFE = bp.SAFE + ["-c", "protocol.file.allow=always"]  # the stand-in for GitHub is a local folder

GIT = "/usr/bin/git"
KEY = "sk" + "_live_" + "a1B2c3D4e5F6g7H8i9J0k1L2"  # built here so this file holds no key shape
results = []


def g(cwd, *a):
    return subprocess.run([GIT, "-C", cwd, *a], check=True, capture_output=True, text=True).stdout.strip()


def commit(work, name, text, msg="change"):
    with open(os.path.join(work, name), "w") as f:
        f.write(text)
    g(work, "add", "-A")
    g(work, "commit", "-q", "-m", msg)


def outcome(work, url):
    try:
        return "ok", bp.backup(work, url, installed_check=False)
    except bp.Refused as e:
        return "refused", str(e)


def case(name, got, want_kind, want_text=""):
    kind, text = got
    ok = kind == want_kind and want_text in text and KEY not in text
    results.append((name, ok, text))


tmp = os.path.realpath(tempfile.mkdtemp(prefix="backup-push-test-"))
try:
    remote = os.path.join(tmp, "remote.git")
    work = os.path.join(tmp, "work")
    subprocess.run([GIT, "init", "-q", "--bare", "-b", "main", remote], check=True)
    subprocess.run([GIT, "clone", "-q", remote, work], check=True, capture_output=True)
    commit(work, "a.txt", "hello\n", "first")
    g(work, "push", "-q", "origin", "main")

    def remote_main():
        return g(remote, "rev-parse", "main")

    def back_to_remote():
        g(work, "reset", "-q", "--hard", remote_main())

    commit(work, "b.txt", "two\n")
    got = outcome(work, remote)
    case("a new commit is pushed", got, "ok", "backed up 1 commit")
    results.append(("GitHub's main now equals ours", remote_main() == g(work, "rev-parse", "main"), ""))
    case("nothing new: says so", outcome(work, remote), "ok", "already backed up")

    before = remote_main()
    commit(work, "k.txt", f"token = '{KEY}'\n", "add key")
    commit(work, "k.txt", "token = ''\n", "remove key")
    case("a key added then removed in a later commit is still caught", outcome(work, remote), "refused",
         "k.txt line 1")
    results.append(("nothing reached GitHub after a refusal", remote_main() == before, ""))
    back_to_remote()

    commit(work, "server.pem", "x\n")
    case("a secret file name is caught", outcome(work, remote), "refused", "server.pem")
    back_to_remote()

    commit(work, ".gitattributes", "* -diff\n")
    commit(work, "k2.txt", f"{KEY}\n")
    case("a file marked binary by .gitattributes is still scanned", outcome(work, remote), "refused", "k2.txt")
    back_to_remote()

    commit(work, "nul.txt", f"\0{KEY}\n")
    case("a key in a file with a NUL byte (read as text) is caught", outcome(work, remote), "refused", "nul.txt")
    back_to_remote()

    commit(work, "plus.txt", f"++ {KEY}\n")
    case("an added line that looks like a file header is still read", outcome(work, remote), "refused", "plus.txt")
    back_to_remote()

    commit(work, "m.txt", "msg\n", f"note {KEY}")
    case("a key in a commit message is caught", outcome(work, remote), "refused", "commit")
    back_to_remote()

    commit(work, "m2.txt", "msg\n", f"title\n\ngpgsig {KEY}")
    case("a message line starting with gpgsig is still read", outcome(work, remote), "refused", "commit")
    back_to_remote()

    os.makedirs(os.path.join(work, "img", "a"), exist_ok=True)
    with open(os.path.join(work, "img", "a", "pic.PNG"), "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n\0\0" + KEY.encode() + b"\0")
    g(work, "add", "-A"); g(work, "commit", "-q", "-m", "picture")
    case("a key inside a picture is caught", outcome(work, remote), "refused", "pic.PNG")
    back_to_remote()

    # GitHub runs workflow files by itself when they are pushed (security-reviewer, 23 Nov 2026)
    AUTO = "GitHub's own automation folder"
    start = remote_main()

    def undo():  # also when a case wrongly went through, so the next one starts clean
        g(remote, "update-ref", "refs/heads/main", start)
        g(work, "reset", "-q", "--hard", start)
        g(work, "clean", "-q", "-f", "-d")

    for name in (".github/workflows/x.yml", ".GitHub/workflows/x.yml", ".github/dependabot.yml", "sub/.github/x.yml"):
        os.makedirs(os.path.join(work, os.path.dirname(name)), exist_ok=True)
        commit(work, name, "on: push\n")
        case(f"{name} is refused", outcome(work, remote), "refused", AUTO)
        results.append((f"{name}: nothing reached GitHub", remote_main() == start, ""))
        undo()
    os.symlink("elsewhere", os.path.join(work, ".github"))
    g(work, "add", "-A"); g(work, "commit", "-q", "-m", "link")
    case("a link named .github is refused", outcome(work, remote), "refused", AUTO)
    undo()
    os.makedirs(os.path.join(work, ".github", "workflows"), exist_ok=True)
    commit(work, ".github/workflows/x.yml", "on: push\n")
    g(work, "rm", "-q", "-r", ".github"); g(work, "commit", "-q", "-m", "remove it")
    case("a workflow added then removed is still refused", outcome(work, remote), "refused", AUTO)
    undo()
    g(work, "checkout", "-q", "-b", "side")
    os.makedirs(os.path.join(work, ".github", "workflows"), exist_ok=True)
    commit(work, ".github/workflows/x.yml", "on: push\n")
    g(work, "checkout", "-q", "main")
    commit(work, "other.txt", "x\n")
    g(work, "merge", "-q", "--no-ff", "-m", "merge", "side")
    g(work, "branch", "-q", "-D", "side")
    case("a workflow that comes in by a merge is refused", outcome(work, remote), "refused", AUTO)
    undo()
    commit(work, "github-notes.md", "about .github folders\n")
    case("a file that only mentions .github is pushed", outcome(work, remote), "ok", "backed up 1 commit")

    for name, text in (("commondir", "../elsewhere\n"), ("objects/info/alternates", "/tmp/elsewhere\n")):
        commit(work, "j.txt", name + "\n")
        path = os.path.join(work, ".git", name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "w").write(text)
        case(f".git/{name} stops it", outcome(work, remote), "refused", "")
        os.remove(path)
        back_to_remote()

    os.makedirs(os.path.join(work, "d\u00e9"), exist_ok=True)
    commit(work, "d\u00e9/" + "x." + "pem", "x\n")
    case("a secret file name in a non-ASCII folder is caught", outcome(work, remote), "refused", "x." + "pem")
    back_to_remote()

    commit(work, "c.txt", f"{KEY}\n")
    g(work, "update-ref", "refs/remotes/origin/main", "HEAD")
    case("moving the local copy of GitHub's main does not skip the scan", outcome(work, remote), "refused", "c.txt")
    back_to_remote()

    for key, val in (("url./tmp/elsewhere.insteadOf", remote), ("url./tmp/elsewhere.pushInsteadOf", remote),
                     ("remote.origin.pushurl", "/tmp/elsewhere"), ("core.sshCommand", "touch /tmp/x"),
                     ("credential.helper", "!touch /tmp/x"), ("include.path", "/tmp/other.gitconfig"),
                     ("http.sslVerify", "false"), ("remote.origin.receivepack", "touch /tmp/x")):
        g(work, "config", "--add", key, val)
        commit(work, "d.txt", key + "\n")
        case(f"the setting {key} stops it", outcome(work, remote), "refused", "git setting")
        g(work, "config", "--unset-all", key)
        back_to_remote()

    case("an origin that isn't the expected address stops it", outcome(work, "https://github.com/x/y.git"),
         "refused", "origin is not exactly")
    os.makedirs(os.path.join(work, "sub"), exist_ok=True)
    case("a subfolder is not the repository", outcome(os.path.join(work, "sub"), remote), "refused", "")
    os.symlink(work, os.path.join(tmp, "link"))
    case("a link to the repository is refused", outcome(os.path.join(tmp, "link"), remote), "refused", "link")

    marker = os.path.join(tmp, "hook-ran")
    commit(work, "e.txt", "five\n")  # before the hooks exist, so the test's own commit runs none
    hooks = [os.path.join(work, ".git", "hooks", h) for h in ("pre-push", "reference-transaction")]
    for hook in hooks:
        with open(hook, "w") as f:
            f.write(f"#!/bin/sh\ntouch {marker}\n")
        os.chmod(hook, 0o755)
    hook = hooks[0]
    case("with a pre-push hook in place, the push still goes", outcome(work, remote), "ok", "backed up 1 commit")
    results.append(("the pre-push and reference-transaction hooks did not run", not os.path.exists(marker), ""))
    for hook in hooks:
        os.remove(hook)

    os.environ["GIT_DIR"] = "/nonexistent"
    os.environ["GIT_CONFIG_GLOBAL"] = os.path.join(tmp, "evil.gitconfig")
    os.environ["GIT_CONFIG_PARAMETERS"] = "'url./tmp/elsewhere.insteadof'='" + remote + "'"
    commit_env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    subprocess.run([GIT, "-C", work, "commit", "-q", "--allow-empty", "-m", "empty"], check=True, env=commit_env)
    case("GIT_ variables in the caller's environment are ignored", outcome(work, remote), "ok", "backed up 1 commit")
    del os.environ["GIT_DIR"], os.environ["GIT_CONFIG_PARAMETERS"], os.environ["GIT_CONFIG_GLOBAL"]

    first = g(work, "rev-list", "--max-parents=0", "HEAD")
    g(work, "replace", first, remote_main())
    commit(work, "f.txt", "six\n")
    case("replace refs stop it", outcome(work, remote), "refused", "replace refs")
    g(work, "replace", "-d", first)
    back_to_remote()

    other = os.path.join(tmp, "other")
    subprocess.run([GIT, "clone", "-q", remote, other], check=True, capture_output=True)
    commit(other, "g.txt", "from another copy\n")
    g(other, "push", "-q", "origin", "main")
    commit(work, "h.txt", "ours\n")
    case("GitHub ahead of us: pull first, never forced", outcome(work, remote), "refused", "pull first")

    r = subprocess.run([sys.executable, "-I", os.path.join(TOOLS, "backup_push.py"), "claude-agents"],
                       capture_output=True, text=True, timeout=30)
    results.append(("the copy in the repo refuses to run (only the root-owned install runs)",
                    r.returncode == 1 and "runs only from /Library/SummerCloude" in r.stdout, r.stdout))
    g(work, "fetch", "-q", "origin")
    back_to_remote()
    commit(work, "i.txt", "seven\n")
    try:
        bp.backup(work, remote)
        results.append(("backup() itself checks the install unless a test turns it off", False, "ran"))
    except bp.Refused as e:
        results.append(("backup() itself checks the install unless a test turns it off", "runs only from" in str(e),
                        str(e)))
    back_to_remote()
    same = [inspect.getsource(bp.scan_diff) == inspect.getsource(sg.scan_diff),
            inspect.getsource(bp.entropy) == inspect.getsource(sg.entropy),
            [(k, r.pattern) for k, r in bp.KEY_SHAPES] == [(k, r.pattern) for k, r in sg.KEY_SHAPES]] + [
            getattr(bp, n).pattern == getattr(sg, n).pattern
            for n in ("SECRET_FILE", "SECRET_FILE_OK", "LONG_RANDOM", "SEQUENCE", "NO_RANDOM_CHECK")] + [
            bp.ENTROPY_MIN == sg.ENTROPY_MIN, bp.DIFF_MAX == sg.DIFF_MAX]
    results.append(("the script's copy of the scan matches studio_guard's", all(same), str(same)))

    for args, want in (([], 2), (["nope"], 2), (["claude-agents", "extra"], 2)):
        r = subprocess.run([sys.executable, "-I", os.path.join(TOOLS, "backup_push.py"), *args],
                           capture_output=True, text=True, timeout=30)
        results.append((f"the command with {args or 'no word'} only prints its usage", r.returncode == want, r.stdout))
finally:
    for k in ("GIT_DIR", "GIT_CONFIG_PARAMETERS", "GIT_CONFIG_GLOBAL"):
        os.environ.pop(k, None)
    shutil.rmtree(tmp, ignore_errors=True)

fails = 0
for name, ok, text in results:
    fails += not ok
    print(("ok   " if ok else "FAIL ") + name + ("" if ok else f"  [{text}]"))
print(f"{len(results)} cases, FAILS {fails}")
sys.exit(1 if fails else 0)
