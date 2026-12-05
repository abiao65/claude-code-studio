"""UserPromptSubmit hook from the studio review (Owner, 20 Nov 2026: "Yes, build"; DETAILS.md step 1, item 9).

A chat loads the rules file, notes and agents when it starts, so a chat that began before they changed still works
from the old text. At each message this compares the newest of those files with the chat's start time and, once per
change, tells the chat and Owner to start a new chat. It only informs: it never blocks a message, and on any error it
stays silent. State (which chat was told about which change) is kept in tools/.state/, ignored by git.
Tests: test_old_rules_notice.py beside this file."""
import json, os, sys, time

HOME = "/Users/you"
SC = "/Users/you/Summercloude"
TOOLS = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(TOOLS, ".state", "old_rules_notice.json")
WATCH_FILES = [f"{HOME}/.claude/CLAUDE.md"]
WATCH_DIRS = [f"{HOME}/.claude/rules", f"{HOME}/.claude/agents", f"{HOME}/.claude/skills", f"{SC}/claude-agents/agents"]
GRACE = 2.0  # seconds: a file saved while the chat was starting is not "after" it


def newest(files=WATCH_FILES, dirs=WATCH_DIRS):
    """(mtime, path) of the most recently changed rules file."""
    best = (0.0, None)
    paths = list(files)
    for d in dirs:
        for root, subdirs, names in os.walk(d, followlinks=True):
            subdirs[:] = [s for s in subdirs if not s.startswith(".")]
            paths += [os.path.join(root, n) for n in names if n.endswith(".md")]
    for p in paths:
        try:
            m = os.stat(p).st_mtime
        except OSError:
            continue
        if m > best[0]:
            best = (m, p)
    return best


def chat_start(transcript_path):
    """When the chat began: the transcript file's creation time."""
    st = os.stat(transcript_path)
    return getattr(st, "st_birthtime", None) or st.st_ctime


def verdict(data, state, files=WATCH_FILES, dirs=WATCH_DIRS):
    """The message to send, or None; updates state in place."""
    sid = data.get("session_id") or ""
    tp = data.get("transcript_path") or ""
    if not sid or not tp or not os.path.exists(tp):
        return None  # a brand-new chat has just read the current rules
    start = chat_start(tp)
    m, path = newest(files, dirs)
    if not path or m <= start + GRACE or state.get(sid) == m:
        return None
    state[sid] = m
    when = time.strftime("%d %b %H:%M", time.localtime(m))
    name = path.replace(HOME, "~")
    return (f"Studio rules changed after this chat started ({name}, {when}). This chat still follows the old text. "
            "Start a new chat for work that should follow the new rules.")


def main():
    try:
        data = json.loads(sys.stdin.read())
        try:
            state = json.load(open(STATE))
        except Exception:
            state = {}
        msg = verdict(data, state)
        if not msg:
            return
        os.makedirs(os.path.dirname(STATE), exist_ok=True)
        if len(state) > 300:
            state = dict(sorted(state.items(), key=lambda kv: kv[1])[-200:])
        with open(STATE, "w") as f:
            json.dump(state, f)
        print(json.dumps({"systemMessage": msg,
                          "hookSpecificOutput": {"hookEventName": "UserPromptSubmit", "additionalContext": msg}}))
    except Exception:
        return


if __name__ == "__main__":
    main()
