# Count-only audit of Claude's messages to Owner in this project's chats (no message text is printed,
# unless --quotes is given: then short quotes of Owner's own complaints about length are printed too.
# Never paste the --quotes output into a message: a quote could hold something private).
import glob, json, re, sys, collections

FILES = sorted(glob.glob("/Users/you/.claude/projects/-Users-you-Summercloude-Exploration/*.jsonl"))
SINCE = "2026-10-05"
COMPLAINT = re.compile(r"overwhelm|too long|super long|simplif|simple english|redundan|repeated|drown|not productive|"
                       r"do(n't| not) understand|i do t understand|organised manner|in full|too much", re.I)

def text_of(msg):
    c = msg.get("content")
    if isinstance(c, str):
        return c
    out = []
    for b in c or []:
        if isinstance(b, dict) and b.get("type") == "text":
            out.append(b.get("text", ""))
    return "\n".join(out)

by_day = collections.defaultdict(list)
big = []
complaints = []
prev_lines = []          # line sets of earlier assistant messages (for repeat detection)
repeat_words = total_words = 0
seen_lines = collections.Counter()
for f in FILES:
    for line in open(f, errors="ignore"):
        try:
            d = json.loads(line)
        except Exception:
            continue
        if d.get("isSidechain"):
            continue
        ts = (d.get("timestamp") or "")[:10]
        if ts < SINCE:
            continue
        m = d.get("message") or {}
        role = m.get("role")
        t = text_of(m)
        if not t.strip():
            continue
        if role == "assistant":
            w = len(t.split())
            by_day[ts].append(w)
            if w >= 400:
                big.append((w, ts))
            in_box = False                   # copy boxes (commands, drafts to copy) are not counted as repeats
            for ln in t.split("\n"):
                ln = ln.strip()
                if ln.startswith("```"):
                    in_box = not in_box
                    continue
                if in_box or len(ln) < 40:
                    continue
                lw = len(ln.split())
                total_words += lw
                if seen_lines[ln]:
                    repeat_words += lw       # a line Owner was already sent, word for word
                seen_lines[ln] += 1
        elif role == "user" and d.get("type") == "user" and not t.startswith("<") and len(t) < 1500:
            if COMPLAINT.search(t):
                complaints.append((ts, t.strip().replace("\n", " ")[:160]))

print("chats:", len(FILES))
print("day        msgs  words  median  longest")
for day in sorted(by_day):
    ws = sorted(by_day[day])
    print(day, "%5d %6d %7d %8d" % (len(ws), sum(ws), ws[len(ws)//2], ws[-1]))
allw = sorted(w for ws in by_day.values() for w in ws)
print("ALL        %5d %6d %7d %8d" % (len(allw), sum(allw), allw[len(allw)//2], allw[-1]))
print("messages of 400+ words:", len(big), "| 800+:", sum(1 for w, _ in big if w >= 800), "| 1200+:", sum(1 for w, _ in big if w >= 1200))
print("words in lines of 40+ characters:", total_words, "| of which a word-for-word repeat of an earlier line: %d (%.0f%%)" % (repeat_words, 100.0 * repeat_words / max(1, total_words)))
print("Owner's messages about length or clarity:", len(complaints))
for ts, t in complaints:
    print("  ", ts, "|", t if "--quotes" in sys.argv else "(text hidden; add --quotes to see it)")
