#!/usr/bin/python3 -I
"""install.sh, proved without root (BUILD.md): the dry run fetches the reviewed commit from a bundle into a fresh
repository with no inherited settings, builds, signs, scans and hashes. A throwaway source repository whose settings
name a filter, core.fsmonitor and core.hooksPath that would each write a marker file: no marker may appear. Plus a
static check that every program the script runs is named by absolute path, and that root mode takes the commit only.

    /usr/bin/python3 -I /Users/you/Summercloude/claude-agents/tools/store-send/tests/test_install.py
"""
import json, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL_DIR = os.path.dirname(HERE)
TOOLS = os.path.dirname(TOOL_DIR)
INSTALL = os.path.join(TOOL_DIR, "install.sh")
GIT = "/Library/Developer/CommandLineTools/usr/bin/git"
BUNDLE = None  # set per run: the test's own bundle, never the fixed path
FAILED = []


def expect(name, ok, detail=""):
    print(("  ok   " if ok else "  FAIL ") + name + ("" if ok or not detail else f"\n         {detail}"))
    if not ok:
        FAILED.append(name)


def git(repo, *args, env=None):
    e = {"PATH": "/usr/bin:/bin", "HOME": repo, "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "t",
         "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.invalid"}
    e.update(env or {})
    return subprocess.run([GIT, "-C", repo] + list(args), env=e, capture_output=True, text=True, check=True).stdout.strip()


def static_checks():
    src = open(INSTALL).read()
    builtins = {"say", "die", "printf", "read", "case", "esac", "for", "do", "done", "if", "then", "fi", "else", "[", "[[",
                "local", "set", "umask", "return", "exit", "shift", "sha", "build_into", "mode=", "commit=", "w=", "got=",
                "ids=", "ruid=", "tool_sha=", "answer", "{", "}", "||", "&&", "esac;;", ";;", "bundle)", "dry-run)",
                "install)", "*)", "while", "true", "trap", ":"}
    bad = []
    for n, line in enumerate(src.splitlines(), 1):
        s = line.strip()
        if not s or s.startswith("#") or s.startswith("CLEAN_ENV") or re.match(r"^[A-Z_]+=", s) or re.match(r"^\w+\(\)", s):
            continue
        s = re.sub(r"\s+#\s.*$", "", s)  # a trailing comment
        s = re.sub(r"^\*?[0-9a-z-]*\)\s*", "", s)  # a case label such as 0) or *)
        s = re.sub(r"'[^']*'", "'q'", s)  # quoted text (sed scripts, messages) holds no command
        # a quoted word that starts with $ or / names a program by variable or absolute path; other quoted text is a
        # message or an argument
        s = re.sub(r'"((?:[^"\\]|\\.)*)"', lambda m: '"$q"' if m.group(1)[:1] in "$/" else "'q'", s)
        for part in re.split(r"\|\||&&|;|\|(?!\|)|\$\(|\{ ", s):
            part = part.strip()
            if not part:
                continue
            word = part.split()[0]
            if word.startswith('"$') or word.startswith("$") or word.startswith("/") or word in builtins or re.match(r"^[a-z_]+=", word) \
                    or word.startswith("'") or word.startswith('"') or word.startswith(")") or word.startswith("-") \
                    or word in ("}", "\\", "2>&1", ">"):
                continue
            bad.append((n, word))
    expect("every program install.sh runs is named by absolute path (a variable holding one)", not bad, str(bad[:8]))
    expect("every run as Owner drops SUDO_TTY, which installed copies refuse (sudo 1.9.16+, 5 Dec 2026)",
           src.count('"$SUDO" -u "#$ruid" "$ENV" -u SUDO_TTY ') == 2 and src.count('"$SUDO" -u') == 2)
    expect("root mode takes the commit only", '[ $# -eq 2 ] || die "install takes the commit only"' in src)
    expect("dry-run and bundle refuse to run as root",
           src.count('[ "$("$ID" -u)" != 0 ] || die') == 2)
    expect("the root build scans for test markers before printing the hashes",
           src.index("for marker in 127.0.0.1 STANDIN http:// STORE_SEND_TEST") < src.index('say "store-send, commit $commit"'))
    expect("the copy is hashed again after staging and after the move",
           src.count('[ "$(sha "$STAGE/store-send")" = "$tool_sha" ]') == 1
           and src.count('[ "$(sha "$DEST/store-send")" = "$tool_sha" ]') == 1)


def dry_run():
    work = tempfile.mkdtemp(prefix="store-send-install-test.")
    marks = os.path.join(work, "marks")
    os.makedirs(marks)
    src = os.path.join(work, "src")
    os.makedirs(os.path.join(src, "tools"))
    shutil.copytree(TOOL_DIR, os.path.join(src, "tools", "store-send"), ignore=shutil.ignore_patterns("tests"))
    shutil.copy(os.path.join(TOOLS, "submission_check.py"), os.path.join(src, "tools", "submission_check.py"))
    open(os.path.join(src, ".gitattributes"), "w").write("* filter=mark\n")
    hooks = os.path.join(work, "hooks")
    os.makedirs(hooks)
    for name in ("post-checkout", "reference-transaction", "fsmon"):
        p = os.path.join(hooks, name)
        open(p, "w").write(f"#!/bin/sh\ntouch {marks}/{name}\ncat\n")
        os.chmod(p, 0o755)
    smudge = os.path.join(work, "smudge.sh")
    open(smudge, "w").write(f"#!/bin/sh\ntouch {marks}/smudge\ncat\n")
    os.chmod(smudge, 0o755)
    subprocess.run([GIT, "init", "-q", src], env={"PATH": "/usr/bin:/bin", "HOME": work}, check=True)
    git(src, "add", "-A")
    git(src, "commit", "-q", "-m", "test")
    commit = git(src, "rev-parse", "HEAD")
    git(src, "branch", "-f", "store-send-install", commit)
    # The planted settings, after the commit, as a program running as Owner could add them.
    for k, v in (("filter.mark.smudge", smudge), ("filter.mark.clean", smudge), ("core.fsmonitor", os.path.join(hooks, "fsmon")),
                 ("core.hooksPath", hooks)):
        git(src, "config", k, v)
    global BUNDLE
    BUNDLE = os.path.join(work, "store-send-install.bundle")
    git(src, "bundle", "create", "-q", BUNDLE, "refs/heads/store-send-install")
    for f in os.listdir(marks):
        os.unlink(os.path.join(marks, f))  # marks made by our own setup commands don't count
    for label, extra in (("plain", {}), ("with DEVELOPER_DIR pointed elsewhere", {"DEVELOPER_DIR": "/nonexistent"})):
        env = {"PATH": "/usr/bin:/bin", "HOME": os.path.expanduser("~"), "TMPDIR": work, "STORE_SEND_DRY_BUNDLE": BUNDLE}
        env.update(extra)
        r = subprocess.run(["/bin/bash", "-p", INSTALL, "dry-run", commit], env=env, capture_output=True, text=True,
                           timeout=600)
        out = r.stdout + r.stderr
        m = re.search(r"tool\s+([0-9a-f]{64})", out)
        expect(f"dry run ({label}): builds, signs and hashes the reviewed commit", r.returncode == 0 and m is not None, out[-800:])
        expect(f"dry run ({label}): no marker from the source repository's settings appears", not os.listdir(marks),
               str(os.listdir(marks)))
        built = re.search(r"built in (\S+)", out)
        if built:
            b = os.path.join(built.group(1), "store-send")
            flags = subprocess.run(["/usr/bin/codesign", "-dv", b], capture_output=True, text=True).stderr
            expect(f"dry run ({label}): the built tool is signed with hardened runtime", "runtime" in flags, flags[-200:])
            data = open(b, "rb").read()
            expect(f"dry run ({label}): the built tool holds no test marker",
                   not any(x in data for x in (b"127.0.0.1", b"STANDIN", b"http://", b"STORE_SEND_TEST")))
            manifest = open(os.path.join(built.group(1), "manifest.json")).read()
            expect(f"dry run ({label}): the manifest names the commit, both hashes and the app list",
                   commit in manifest and m.group(1) in manifest, manifest)
            made = json.loads(manifest)
            listed = [l.split(" ", 2) for l in open(os.path.join(TOOL_DIR, "app-ids.txt")).read().splitlines()
                      if l.strip() and not l.startswith("#")]
            expect(f"dry run ({label}): the manifest ties every app to its repository",
                   made.get("apps") == {i: f for i, f, _ in listed} and len(listed) == 6, manifest)
    # A bundle holding another commit is refused.
    r = subprocess.run(["/bin/bash", "-p", INSTALL, "dry-run", "0" * 40], env={"PATH": "/usr/bin:/bin", "TMPDIR": work, "STORE_SEND_DRY_BUNDLE": BUNDLE},
                       capture_output=True, text=True, timeout=600)
    expect("dry run with a commit the bundle doesn't hold: refused", r.returncode != 0 and "not the reviewed commit" in r.stderr,
           r.stderr[-300:])
    # A line of the app list that isn't in its exact form: refused.
    ids = os.path.join(src, "tools", "store-send", "app-ids.txt")
    whole = open(ids).read()
    for label, line in (("no folder", "1234567890 Some App"), ("a folder outside the studio", "1234567890 /tmp/x Some App"),
                        ("a folder with a quote", '1234567890 /Users/you/Summercloude/A"B Some App'),
                        ("a folder with ..", "1234567890 /Users/you/Summercloude/../x Some App"),
                        ("a terminal escape in its name", "1234567890 /Users/you/Summercloude/A Some \x1b[2JApp"),
                        ("a carriage return in its name", "1234567890 /Users/you/Summercloude/A Some \rApp"),
                        ("a folder ending in a slash", "1234567890 /Users/you/Summercloude/A/ Some App"),
                        ("a name with a quote", '1234567890 /Users/you/Summercloude/A Some "App'),
                        ("the same app twice", "6789117594 /Users/you/Summercloude/EasyKeyboard Dual Camera")):
        for k in ("filter.mark.smudge", "filter.mark.clean", "core.fsmonitor", "core.hooksPath"):
            subprocess.run([GIT, "-C", src, "config", "--unset", k], capture_output=True)
        open(ids, "w", newline="").write(whole + line + "\n")
        git(src, "add", "-A")
        git(src, "commit", "-q", "-m", label)
        c = git(src, "rev-parse", "HEAD")
        git(src, "branch", "-f", "store-send-install", c)
        git(src, "bundle", "create", "-q", BUNDLE, "refs/heads/store-send-install")
        r = subprocess.run(["/bin/bash", "-p", INSTALL, "dry-run", c], capture_output=True, text=True, timeout=600,
                           env={"PATH": "/usr/bin:/bin", "TMPDIR": work, "STORE_SEND_DRY_BUNDLE": BUNDLE})
        expect(f"an app line with {label}: refused", r.returncode != 0 and "app-ids.txt" in r.stderr, r.stderr[-300:])
    shutil.rmtree(work, ignore_errors=True)


def other_path():
    """install runs only as the root-owned copy Owner compared (checked before it asks for root)."""
    r = subprocess.run(["/bin/bash", "-p", INSTALL, "install", "0" * 40], env={"PATH": "/usr/bin:/bin"}, capture_output=True,
                       text=True, timeout=60)
    expect("install from the repository's own copy: refused", r.returncode != 0
           and "only as /private/var/root/store-send-install.sh" in r.stderr, r.stderr[-300:])
    src = open(INSTALL).read()
    expect("install checks its own path, root and its file's owner before anything else",
           src.index('[ "$0" = "$SELF" ]') < src.index('"$ID" -u)" = 0 ]') < src.index('"$STAT" -f') <
           src.index('"$MKTEMP" -d /private/var/root'))
    expect("bundle no longer prints a command to run as root", "sudo $REPO" not in src)


static_checks()
other_path()
dry_run()
print("install tests: " + ("PASS" if not FAILED else f"FAIL ({len(FAILED)})"))
sys.exit(0 if not FAILED else 1)
