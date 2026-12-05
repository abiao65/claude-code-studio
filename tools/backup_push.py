"""Backs up one of the studio's two private repositories to its own GitHub address without asking Owner (Owner,
21 Nov 2026, decision 3: "yes"). Design: /Users/you/Summercloude/Exploration/studio-v6/studio-review/
DETAILS.md, "Decision 3, as built". Every other push still asks: the guard and the ask rules are unchanged.

This file is the reviewed source. The copy that runs without a prompt is installed by Owner, root-owned, at
INSTALL_PATH, and the allow rules name only these two commands, character for character:
  /usr/bin/env -i /Library/Developer/CommandLineTools/usr/bin/python3 -I /Library/SummerCloude/backup_push.py claude-agents
  /usr/bin/env -i /Library/Developer/CommandLineTools/usr/bin/python3 -I /Library/SummerCloude/backup_push.py knowledge
`env -i` starts Python with an empty environment, so no library can be injected into it. It refuses to run from
anywhere else, if it or a folder above it can be changed by anyone but root, or if its environment is not empty. It imports
nothing from a folder a chat can write to, and uses the Mac's own root-owned Python and git, not the shims in
/usr/bin that follow DEVELOPER_DIR. The scan lists are copies of studio_guard.py's; test_backup_push.py checks they
still match.

It pushes only the commit `main` points to, to `main` at the literal GitHub address, never forced, from a throwaway
bare repository that borrows the real one's objects, so the real repository's settings are never read at push time.
Global and system git settings are switched off for every git call. Before pushing it refuses, and pushes nothing,
on any doubt:
  - the folder is not exactly the named repository (a link, a subfolder, a .git file, commondir or alternates);
  - a repository setting is not on a short list of known, harmless keys, or origin is not exactly its address;
  - replace refs, grafts, a shallow file or .git/info/attributes exist;
  - GitHub's main (read from GitHub, not the local copy of it) is not an ancestor of ours: it never forces;
  - an outgoing commit, or the folder as it would stand on GitHub, holds anything in a `.github` folder, in any letter
    case, because GitHub runs workflow files there by itself;
  - an outgoing commit holds a secret file name, a key shape or a long random string, in any file (also files with
    NUL bytes, read as text) or in its message and headers. It names the file and line, never the value.
After the push it reads GitHub again and says so if GitHub's main is not our commit.
Log: ~/Library/Logs/backup_push.log. Tests: test_backup_push.py."""
import math, os, pwd, re, shutil, stat, subprocess, sys, tempfile, time

sys.dont_write_bytecode = True

INSTALL_PATH = "/Library/SummerCloude/backup_push.py"
TARGETS = {
    "claude-agents": ("/Users/you/Summercloude/claude-agents",
                      "https://github.com/YOUR-GITHUB-NAME/claude-agents.git"),
    "knowledge": ("/Users/you/Summercloude/Knowledge",
                  "https://github.com/YOUR-GITHUB-NAME/summercloude-knowledge.git"),
}
GIT = "/Library/Developer/CommandLineTools/usr/bin/git"
HOME = pwd.getpwuid(os.getuid()).pw_dir  # not $HOME
LOG = os.path.join(HOME, "Library", "Logs", "backup_push.log")
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
NET_TIMEOUT = 120  # seconds for ls-remote and push (unsourced)
FETCH_REFSPEC = "+refs/heads/*:refs/remotes/origin/*"
SAFE = ["-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", "-c", "protocol.allow=never",
        "-c", "protocol.https.allow=always", "-c", "credential.helper=", "-c", "credential.helper=osxkeychain"]

# Repository settings allowed (global and system settings are switched off for every call).
ALLOWED = [
    (r"core\.(repositoryformatversion|filemode|bare|logallrefupdates|ignorecase|precomposeunicode|autocrlf|"
     r"quotepath)", None),
    (r"user\.(name|email)", None),
    (r"branch\.[^.]+\.remote", "origin"),
    (r"branch\.[^.]+\.merge", r"refs/heads/[\w./-]+"),
    (r"remote\.origin\.fetch", re.escape(FETCH_REFSPEC)),
    (r"remote\.origin\.url", None),  # checked against the exact address below
]

# ---- copies of studio_guard.py's scan (test_backup_push.py checks they match) ----
SECRET_FILE = re.compile(r"(^|/)(secrets\.swift$|\.env(\.[^/]*)?$|\.dev\.vars(\.[^/]*)?$|[^/]*\.(p8|pem|key|p12)$|"
                         r"\.netrc$|\.npmrc$|hosts\.yml$)", re.I)
SECRET_FILE_OK = re.compile(r"\.(example|sample|template)$", re.I)
KEY_SHAPES = [
    ("an Anthropic key", re.compile(r"sk-ant-[A-Za-z0-9_-]{20,}")),
    ("an OpenAI-style key", re.compile(r"\bsk-(?:proj-)?[A-Za-z0-9_-]{32,}")),
    ("a Stripe key", re.compile(r"\b(?:sk|rk)_(?:live|test)_[0-9A-Za-z]{16,}")),
    ("a Stripe webhook secret", re.compile(r"\bwhsec_[A-Za-z0-9]{20,}")),
    ("an AWS key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("a GitHub token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{40,}")),
    ("a Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("a Google API key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}")),
    ("a private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("a signed token (JWT)", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("a password inside a web address", re.compile(r"\b[a-z][a-z0-9+.-]*://[^/\s:@'\"]+:[^/\s:@'\"]{6,}@")),
]
LONG_RANDOM = re.compile(r"[A-Za-z0-9+_=-]{32,}")
ENTROPY_MIN = 4.3
SEQUENCE = re.compile(r"abcdefgh|ABCDEFGH|01234567|qwertyui")
NO_RANDOM_CHECK = re.compile(r"(^|/)(package-lock\.json|npm-shrinkwrap\.json|yarn\.lock|pnpm-lock\.yaml|"
                             r"Package\.resolved|[^/]*\.lock|[^/]*\.svg|[^/]*\.pbxproj|[^/]*\.min\.js|[^/]*\.map)$")
DIFF_MAX = 8_000_000
# Only here: pictures and documents, left out of the text scan (their bytes are searched for key shapes instead).
BINARY_KINDS = re.compile(r"\.(png|jpe?g|gif|webp|heic|ico|icns|pdf|car|ttf|otf|woff2?|mp4|mov|m4a|mp3|wav|zip)$",
                          re.I)
PICTURE_PATHSPECS = [f":(exclude,glob,icase)**/*.{e}" for e in
                     "png jpg jpeg gif webp heic ico icns pdf car ttf otf woff woff2 mp4 mov m4a mp3 wav zip".split()]


def entropy(s):
    counts = {}
    for c in s:
        counts[c] = counts.get(c, 0) + 1
    return -sum(v / len(s) * math.log2(v / len(s)) for v in counts.values())


def scan_diff(diff_text, skip_random=None):
    """[(file, line number, kind)] for added lines that look like secrets. Follows each hunk's line count, so an
    added line that looks like a file header is still read."""
    found, path, line_no, left = [], None, 0, 0
    for line in diff_text.split("\n"):
        if left > 0:
            if line.startswith("+") or line.startswith(" "):
                if line.startswith("+"):
                    text = line[1:]
                    for kind, rx in KEY_SHAPES:
                        if rx.search(text):
                            found.append((path, line_no, kind))
                            break
                    else:
                        if path and not NO_RANDOM_CHECK.search(path) and not (skip_random and skip_random.search(
                                path)) and "base64," not in text:
                            for tok in LONG_RANDOM.findall(text):
                                if (re.search(r"[a-z]", tok) and re.search(r"[A-Z]", tok) and re.search(r"\d", tok)
                                        and not SEQUENCE.search(tok) and entropy(tok) >= ENTROPY_MIN):
                                    found.append((path, line_no, "a long random string, which may be a key"))
                                    break
                line_no += 1
                left -= 1
            continue
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else line[4:]
            continue
        m = re.match(r"@@ -\S+ \+(\d+)(?:,(\d+))? @@", line)
        if m:
            line_no, left = int(m.group(1)), int(m.group(2)) if m.group(2) is not None else 1
    return found
# ---- end of copies ----


class Refused(Exception):
    pass


def clean_env():
    return {"HOME": HOME, "PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "LANG": "en_US.UTF-8", "GIT_TERMINAL_PROMPT": "0",
            "GIT_NO_REPLACE_OBJECTS": "1", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"}


def run(args, timeout=30):
    return subprocess.run([GIT, "--no-replace-objects", *SAFE, *args], capture_output=True, timeout=timeout,
                          env=clean_env(), stdin=subprocess.DEVNULL)


def git(repo, *args, timeout=30):
    r = run(["-C", repo, *args], timeout)
    if r.returncode != 0:
        raise Refused(f"git {args[0]} failed")
    return r.stdout.decode("utf-8", "replace")


def check_installed():
    """The running copy must be the root-owned one, unchangeable by anyone but root, all the way up, started by
    `env -i` (macOS itself adds only LC_CTYPE and __CF_USER_TEXT_ENCODING, checked 21 Nov 2026)."""
    me = os.path.realpath(__file__)
    if me != INSTALL_PATH:
        raise Refused(f"it runs only from {INSTALL_PATH}, installed by Owner")
    extra = sorted(set(os.environ) - {"LC_CTYPE", "__CF_USER_TEXT_ENCODING"})
    if extra:
        raise Refused("it must be started with /usr/bin/env -i, and its environment is not empty")
    p = me
    while True:
        st = os.lstat(p)
        if st.st_uid != 0 or st.st_mode & (stat.S_IWGRP | stat.S_IWOTH) or stat.S_ISLNK(st.st_mode):
            raise Refused(f"{p} can be changed by someone other than root")
        if p == "/":
            break
        p = os.path.dirname(p)


def check_folder(repo):
    if os.path.realpath(repo) != repo or os.path.islink(repo):
        raise Refused("the folder is a link to somewhere else")
    dot = os.path.join(repo, ".git")
    if os.path.islink(dot) or not os.path.isdir(dot):
        raise Refused("its .git is not a plain folder")
    if os.path.realpath(git(repo, "rev-parse", "--show-toplevel").strip()) != repo:
        raise Refused("the folder is not the top of its repository")
    common = git(repo, "rev-parse", "--git-common-dir").strip()
    if os.path.realpath(os.path.join(repo, common)) != dot:
        raise Refused("its git folder is somewhere else")
    for f in ("info/grafts", "shallow", "info/attributes", "commondir", "objects/info/alternates"):
        if os.path.exists(os.path.join(dot, f)):
            raise Refused(f".git/{f} exists, which can change what the scan sees")
    if git(repo, "for-each-ref", "refs/replace").strip():
        raise Refused("it has replace refs, which can hide commits from the scan")


def check_settings(repo, url):
    out = git(repo, "config", "--local", "--list", "--null")  # the repository's own file; others are off
    urls = []
    for entry in out.split("\0"):
        if not entry:
            continue
        key, _, val = entry.partition("\n")
        key = key.lower()
        for pat, want in ALLOWED:
            if re.fullmatch(pat, key):
                if want is not None and not re.fullmatch(want, val):
                    raise Refused(f"the git setting {key} has a value the backup doesn't know")
                break
        else:
            raise Refused(f"the git setting {key} is not on the backup's list of known settings")
        if key == "remote.origin.url":
            urls.append(val)
    if urls != [url]:
        raise Refused("origin is not exactly its GitHub address")


def github_main(bare, url):
    r = run(["--git-dir", bare, "ls-remote", "--heads", url, "refs/heads/main"], NET_TIMEOUT)
    if r.returncode != 0:
        raise Refused("GitHub could not be reached")
    line = r.stdout.decode("utf-8", "replace").strip()
    sha = line.split()[0] if line else ""
    if line and not re.fullmatch(r"[0-9a-f]{40}", sha):
        raise Refused("GitHub's answer could not be read")
    return sha


def scan(repo, ours, theirs):
    rng = f"{theirs}..{ours}"
    names = git(repo, "-c", "core.quotePath=false", "log", "-z", "--format=", "--name-only", "--no-renames",
                "--diff-merges=first-parent", rng)
    # GitHub runs what is in .github by itself when it is pushed, so nothing may put a file there: not in any outgoing
    # commit, and not in the folder as it would stand on GitHub (security-reviewer, 23 Nov 2026)
    tree = git(repo, "-c", "core.quotePath=false", "ls-tree", "-r", "-z", "--name-only", "--full-tree", ours)
    auto = sorted({n.strip() for n in (names + "\0" + tree).split("\0")
                   if ".github" in n.strip().lower().split("/")})
    if auto:
        raise Refused(f"it would push GitHub's own automation folder ({', '.join(auto[:5])})")
    bad = sorted({n for n in names.split("\0") if n.strip() and SECRET_FILE.search(n.strip())
                  and not SECRET_FILE_OK.search(n.strip())})
    if bad:
        raise Refused(f"an outgoing commit holds a secret file ({', '.join(b.strip() for b in bad[:5])})")
    # every file read as text, NUL bytes or not, except pictures and documents, whose bytes are checked below
    diff = git(repo, f"--attr-source={EMPTY_TREE}", "-c", "core.attributesFile=/dev/null", "-c",
               "core.quotePath=false", "log", "-p", "--text", "--format=", "--no-color", "--no-ext-diff",
               "--no-textconv", "-U0", "--diff-merges=first-parent", rng, "--", ".", *PICTURE_PATHSPECS, timeout=60)
    if len(diff) > DIFF_MAX:
        raise Refused("the outgoing commits are too large for the scan to read")
    hits = scan_diff(diff)
    raw = git(repo, "-c", "core.quotePath=false", "log", "-z", "--raw", "--no-abbrev", "--no-renames", "--format=",
              "--diff-merges=first-parent", rng).split("\0")
    for meta, path in zip(raw[0::2], raw[1::2]):
        fields = meta.strip().split()
        if len(fields) < 4 or not BINARY_KINDS.search(path) or set(fields[3]) == {"0"}:
            continue
        r = run(["-C", repo, "cat-file", "blob", fields[3]], 30)
        data = r.stdout.decode("latin-1") if r.returncode == 0 else ""
        for kind, rx in KEY_SHAPES:
            if rx.search(data):
                hits.append((path, 0, kind))
                break
    commits = [c for c in git(repo, "rev-list", rng).split("\n") if c]
    for c in commits:  # messages, author lines and any other header
        raw = git(repo, "cat-file", "commit", c)
        head, sep, message = raw.partition("\n\n")
        sig = re.search(r"(?:^|\n)gpgsig [^\n]*(?:\n [^\n]*)*", head)  # a signature only in the header block
        if sig:
            head = head[:sig.start()] + "\n" + head[sig.end():]
            for kind, rx in KEY_SHAPES:  # random-looking by nature, so only key shapes are looked for in it
                if rx.search(sig.group(0)):
                    hits.append((f"(commit {c[:9]} signature)", 0, kind))
                    break
        body = (head + sep + message).split("\n")
        hits += scan_diff(f"+++ b/(commit {c[:9]})\n@@ -0,0 +1,{len(body)} @@\n" + "\n".join("+" + l for l in body))
    if hits:
        where = "; ".join(f"{p} line {n}: {k}" for p, n, k in hits[:5])
        raise Refused(f"an outgoing commit may hold a secret ({where}); the value is not shown")
    return len(commits)


def backup(repo, url, installed_check=True):
    """Returns a one-line result; raises Refused on any doubt before anything is pushed."""
    if installed_check:
        check_installed()
    check_folder(repo)
    check_settings(repo, url)
    ours = git(repo, "rev-parse", "--verify", "refs/heads/main^{commit}").strip()
    bare = tempfile.mkdtemp(prefix="backup-push-")
    try:
        r = run(["init", "-q", "--bare", "--template=", bare])
        if r.returncode != 0:
            raise Refused("a working copy for the push could not be made")
        os.makedirs(os.path.join(bare, "objects", "info"), exist_ok=True)
        with open(os.path.join(bare, "objects", "info", "alternates"), "w") as f:
            f.write(os.path.join(repo, ".git", "objects") + "\n")
        theirs = github_main(bare, url)
        if not theirs:
            raise Refused("GitHub has no main yet; a first push waits for Owner")
        if run(["-C", repo, "cat-file", "-e", theirs + "^{commit}"]).returncode != 0:
            raise Refused("GitHub has commits this copy doesn't; pull first")
        if run(["-C", repo, "merge-base", "--is-ancestor", theirs, ours]).returncode != 0:
            raise Refused("this copy's main does not build on GitHub's; pull first (it never forces)")
        if ours == theirs:
            return "already backed up: GitHub has every commit"
        n = scan(repo, ours, theirs)
        try:
            r = run(["--git-dir", bare, "-c", "push.followTags=false", "-c", "push.recurseSubmodules=no",
                     "-c", "push.gpgSign=false", "push", "--no-verify", "--porcelain", url,
                     f"{ours}:refs/heads/main"], NET_TIMEOUT)
        except subprocess.TimeoutExpired:
            raise Pushed("the push timed out, so whether it reached GitHub is not known; check with git status")
        if r.returncode != 0:
            raise Refused("GitHub refused the push (it may have moved on; pull first)")
        try:
            after = github_main(bare, url)
        except Refused:
            raise Pushed("pushed, but GitHub could not be read again to confirm it")
        if after != ours:
            raise Pushed(f"pushed, but GitHub's main is now {after[:9]}, not our {ours[:9]}: Owner should look")
        if run(["-C", repo, "update-ref", "refs/remotes/origin/main", ours]).returncode != 0:
            return f"backed up {n} commit{'s' if n != 1 else ''} (the local copy of GitHub's main was not updated)"
        return f"backed up {n} commit{'s' if n != 1 else ''} to {url}"
    finally:
        shutil.rmtree(bare, ignore_errors=True)


class Pushed(Exception):
    """Something after the push went wrong: the push itself happened or may have."""


def log(line):
    try:
        with open(LOG, "a") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {line}\n")
    except OSError:
        pass


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in TARGETS:
        print("Usage: backup_push.py claude-agents|knowledge")
        return 2
    name = sys.argv[1]
    repo, url = TARGETS[name]
    try:
        msg = backup(repo, url)
    except Refused as e:
        log(f"{name} refused: {e}")
        print(f"Not pushed: {e}. Nothing left this Mac. Push it the usual way; it waits for Owner's OK.")
        return 1
    except Pushed as e:
        log(f"{name} after the push: {e}")
        print(f"{name}: {e}.")
        return 3
    except subprocess.TimeoutExpired:
        log(f"{name} refused: timed out before the push")
        print("Not pushed: git took too long before the push. Push it the usual way; it waits for Owner's OK.")
        return 1
    log(f"{name} {msg}")
    print(f"{name}: {msg}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
