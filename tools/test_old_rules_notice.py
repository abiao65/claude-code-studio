"""Tests for old_rules_notice.py and config_change_log.py (studio review, Owner 20 Nov 2026: "Yes, build").
Uses made-up rules files and transcripts in the system's temporary folder; reads no real chat.
Run: /usr/bin/python3 -I /Users/you/Summercloude/claude-agents/tools/test_old_rules_notice.py"""
import json, os, shutil, subprocess, sys, tempfile, time

sys.dont_write_bytecode = True
TOOLS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TOOLS)
import old_rules_notice as n

d = tempfile.mkdtemp(prefix="old-rules-test-")
results = []
try:
    rules = os.path.join(d, "CLAUDE.md")
    notes = os.path.join(d, "rules")
    os.makedirs(notes)
    open(rules, "w").write("old\n")
    old = time.time() - 3600
    os.utime(rules, (old, old))
    transcript = os.path.join(d, "chat.jsonl")
    open(transcript, "w").write("{}\n")
    data = {"session_id": "s1", "transcript_path": transcript}
    state = {}
    F, D = [rules], [notes]

    results.append(("rules older than the chat: no notice", n.verdict(data, state, F, D) is None))
    new = time.time() + 60
    os.utime(rules, (new, new))
    msg = n.verdict(data, state, F, D)
    results.append(("rules changed after the chat started: notice", bool(msg) and "CLAUDE.md" in msg))
    results.append(("same change, next message: no repeat", n.verdict(data, state, F, D) is None))
    note = os.path.join(notes, "x.md")
    open(note, "w").write("x\n")
    os.utime(note, (new + 30, new + 30))
    msg2 = n.verdict(data, state, F, D)
    results.append(("a note changed later: a new notice", bool(msg2) and "x.md" in msg2))
    results.append(("a brand-new chat with no transcript yet: no notice",
                    n.verdict({"session_id": "s2", "transcript_path": os.path.join(d, "none.jsonl")}, {}, F, D) is None))

    r = subprocess.run([sys.executable, "-I", os.path.join(TOOLS, "old_rules_notice.py")], input="{not json",
                       capture_output=True, text=True, timeout=10)
    results.append(("a broken input: silent, exit 0", r.returncode == 0 and r.stdout == ""))

    log = os.path.join(d, "config_changes.log")
    r = subprocess.run([sys.executable, "-I", os.path.join(TOOLS, "config_change_log.py")],
                       input=json.dumps({"source": "user_settings", "file_path": "/x/settings.json",
                                         "session_id": "test-run", "content": "SHOULD-NOT-BE-LOGGED"}),
                       capture_output=True, text=True, timeout=10, env={**os.environ, "CONFIG_CHANGE_LOG": log})
    tail = open(log).read() if os.path.exists(log) else ""
    results.append(("settings change logged, its content never, and it never blocks",
                    r.returncode == 0 and r.stdout == "" and "user_settings\t/x/settings.json\ttest-run" in tail
                    and "SHOULD-NOT" not in tail))
finally:
    shutil.rmtree(d, ignore_errors=True)

fails = 0
for name, ok in results:
    fails += not ok
    print(("ok   " if ok else "FAIL ") + name)
print(f"{len(results)} cases, FAILS {fails}")
sys.exit(1 if fails else 0)
