"""Tests for folder_guard.py, the guard behind Owner's folder rule (20 Nov 2026: "all project work must seat within
the project folder"). Each case pipes a made-up hook input to the guard and checks its answer: "deny", "ask", or None
(no answer, the call goes on). Reads the real disk to see what exists; writes nothing except the guard's own log.
Run: /usr/bin/python3 -I /Users/you/Summercloude/claude-agents/tools/test_folder_guard.py"""
import json, os, subprocess, sys

TOOLS = os.path.dirname(os.path.abspath(__file__))
GUARD = os.path.join(TOOLS, "folder_guard.py")
SC = "/Users/you/Summercloude"
HOME = "/Users/you"
NIGHT = open(os.path.join(TOOLS, "folder_guard_night_command.txt")).read()

def bash(cmd, cwd=f"{SC}/Exploration"):
    return {"tool_name": "Bash", "tool_input": {"command": cmd}, "cwd": cwd}

def write(path, cwd=f"{SC}/Exploration"):
    return {"tool_name": "Write", "tool_input": {"file_path": path, "content": "x"}, "cwd": cwd}

CASES = [
    # the real mistake, exactly as it was run
    ("the night-folder command, line breaks and all", bash(NIGHT), "ask"),
    ("Write into a new top-level folder", write(f"{SC}/night-run/.claude/settings.json"), "ask"),
    ("mkdir -p a new top-level folder's subfolder", bash(f"mkdir -p {SC}/night-run/copies"), "ask"),
    ("git clone into a new top-level folder", bash(f"git clone https://example.com/x.git {SC}/night-run/x"), "ask"),
    ("git clone with no target, from Summercloude", bash("git clone https://example.com/zz-guard-repo.git", cwd=SC), "ask"),
    ("cd to Summercloude, then mkdir", bash(f"cd {SC} && mkdir zz-guard-foo"), "ask"),
    ("git worktree add beside a project", bash("git worktree add ../zz-guard-wt", cwd=f"{SC}/PlainTextEditor"), "ask"),
    ("Write a loose file in Summercloude", write(f"{SC}/zz-guard-test.md"), "deny"),
    ("cp a file into Summercloude itself", bash(f"cp zz-a.md {SC}/"), "deny"),
    ("CP in capitals", bash(f"CP zz-a.md {SC}/"), "deny"),
    ("MKDIR in capitals, by its path", bash(f"/bin/MKDIR {SC}/zz-guard-foo"), "ask"),
    ("CD isn't a folder change", bash("CD /private/tmp; touch loose.md", cwd=SC), "deny"),
    ("=cd isn't either", bash("=cd /private/tmp; touch loose.md", cwd=SC), "deny"),
    ("nor /usr/bin/cd", bash("/usr/bin/cd /private/tmp; touch loose.md", cwd=SC), "deny"),
    ("command cd may not be", bash("command cd /private/tmp; touch loose.md", cwd=SC), "deny"),
    ("sudo cd isn't", bash("sudo cd /private/tmp; touch loose.md", cwd=SC), "deny"),
    ("cd is", bash("cd /private/tmp; touch loose.md", cwd=SC), None),
    ("after a quote with an apostrophe", bash(f"echo $'it\\'s'; cp zz-a.md {SC}/"), "deny"),
    ("a path in an ANSI quote", bash("cp zz-a.md $'" + SC + "\\x2f'"), "deny"),
    ("after << in quotes", bash(f"grep '<<EOF' a\ncp zz-a.md {SC}/"), "deny"),
    ("after << in quotes, with a line of that word", bash(f"echo \"<<EOF\"\ncp zz-a.md {SC}/\nEOF"), "deny"),
    ("the body of a real heredoc is text", bash(f"cat <<'EOF'\ncp zz-a.md {SC}/\nEOF"), None),
    ("zsh's =mkdir", bash(f"=mkdir {SC}/zz-guard-foo"), "ask"),
    ("Write a loose file in the home folder", write(f"{HOME}/zz-guard-test.txt"), "deny"),
    ("mkdir a folder in the home folder", bash("mkdir ~/zz-guard-newdir"), "deny"),
    # after the shell's own words (24 Nov 2026: these were not read)
    ("mkdir after if", bash("if mkdir ~/zz-guard-k; then :; fi"), "deny"),
    ("mkdir after until", bash("until mkdir ~/zz-guard-k; do sleep 1; done"), "deny"),
    ("a cd inside if that may fail", bash("if cd \"$UNK\"; then :; fi; touch zz-guard-k1", cwd=HOME), "deny"),
    ("time, then if", bash("time if touch ~/zz-guard-k1; then :; fi"), "deny"),
    ("a cd inside elif", bash("if false; then :; elif cd /private/tmp; then :; fi; touch zz-guard-k1", cwd=HOME), "deny"),
    ("a setting for one command", bash(f"D={HOME}; if D=/private/tmp true; then :; fi; touch $D/zz-guard-k1"), "deny"),
    ("if cd, then mkdir", bash(f"if cd {HOME}; then mkdir zz-guard-k; fi"), "deny"),
    ("redirect into a home-folder file", bash("echo hi > ~/zz-guard-a.txt"), "deny"),
    ("variable set on its own line, then used", bash(f"D={HOME}\ntouch \"$D/zz-guard-b.txt\""), "deny"),
    ("edit an existing loose file", write(f"{SC}/AIDE_PORTFOLIO_STRATEGY.md"), None),
    ("Write inside a project", write(f"{SC}/PlainTextEditor/zz-guard-test.md"), None),
    ("mkdir -p inside a project, relative", bash("mkdir -p Exploration/studio-v6/zz-guard-x", cwd=SC), None),
    ("Write inside ~/.claude", write(f"{HOME}/.claude/projects/zz-guard/memory/x.md"), None),
    ("redirect to /dev/null", bash("ls 2>/dev/null > /dev/null"), None),
    ("a heredoc body is not a command", bash(f"cat > {SC}/Exploration/zz-guard-h.md <<'EOF'\nmkdir ~/zz-guard-in-heredoc\nEOF"), None),
    ("a path from command output is not seen", bash("mkdir \"$(pwd)/zz-guard-sub\""), None),
    ("scratch folder outside home", write("/private/tmp/zz-guard/x.txt"), None),
    ("a broken input", None, None),
    # found by the second agent, 20 Nov 2026: stream redirects are not paths
    ("2>&1 from the home folder", bash(f"mkdir -p {SC}/Exploration/studio-v6/zz-guard-y 2>&1", cwd=HOME), None),
    ("2>&1 after cd to Summercloude", bash(f"cd {SC} && cp Exploration/zz-a.md Exploration/zz-b.md 2>&1"), None),
    ("git clone with 2>&1 asks only about the repo", bash(f"cd {SC} && git clone https://example.com/zz-guard-r.git 2>&1"), "ask"),
    # a cd we cannot follow: relative paths after it are not judged
    ("cd to a folder from command output", bash("T=$(mktemp -d); cd \"$T\" && mkdir work", cwd=SC), None),
    # commands split over lines
    ("mkdir split with a backslash", bash("mkdir -p \\\n/Users/you/zz-guard-c"), "deny"),
    ("git clone split with a backslash", bash(f"git clone https://example.com/x.git \\\n  {SC}/zz-guard-d"), "ask"),
    ("a quoted message over two lines", bash("mkdir ~/zz-guard-e && git commit -m \"a\nb\""), "deny"),
    ("a > inside a quoted script over lines", bash(f"cd {SC} && python3 -c \"\nif a > b:\n    pass\n\""), None),
    ("an apostrophe in a comment", bash("# don't\nmkdir ~/zz-guard-k2\nX=\"$(printf \"it's\")\""), "deny"),
    ("a # inside a word", bash("echo a#b; mkdir ~/zz-guard-k2"), "deny"),
    ("a # in ${#x}", bash("echo ${#x}; mkdir ~/zz-guard-k2"), "deny"),
    ("a comment that names a mkdir", bash("ls # mkdir ~/zz-guard-k2"), None),
    ("a comment, then a command on the next line", bash("echo a # note\nmkdir ~/zz-guard-i"), "deny"),
    ("a herestring does not hide later lines", bash("cat <<< hi\nmkdir ~/zz-guard-f"), "deny"),
    # more creating forms
    ("install -d", bash("install -d ~/zz-guard-g"), "deny"),
    ("git -c key=value clone", bash("git -c a=b clone https://example.com/zz-guard-h.git", cwd=SC), "ask"),
    # found on the re-check: a quote the reader misreads must not hide later lines
    ("a $'...' quote, then mkdir", bash("printf $'it\\'s'\nmkdir ~/zz-guard-j", cwd=HOME), "deny"),
    ("a heredoc line ending in a backslash", bash(f"cat > {SC}/Exploration/zz-guard-k.md <<'EOF'\nline \\\nEOF\nmkdir ~/zz-guard-k"), "deny"),
    ("arithmetic (( 3 > 2 )) is not a redirect", bash(f"cd {SC} && (( 3 > 2 )) && echo yes"), None),
]

def run(payload):
    data = "{not json" if payload is None else json.dumps(payload)
    r = subprocess.run([sys.executable, "-I", GUARD], input=data, capture_output=True, text=True, timeout=10)
    if r.returncode != 0:
        return f"exit {r.returncode}: {r.stderr.strip()[:200]}"
    out = r.stdout.strip()
    if not out:
        return None
    return json.loads(out)["hookSpecificOutput"]["permissionDecision"]

if not os.path.exists(GUARD):
    print(f"FAIL: no guard at {GUARD}")
    sys.exit(1)

fails = 0
for name, payload, want in CASES:
    got = run(payload)
    ok = got == want
    fails += not ok
    print(("ok   " if ok else "FAIL ") + f"{name}: want {want}, got {got}")
print(f"{len(CASES)} cases, FAILS {fails}")
sys.exit(1 if fails else 0)
