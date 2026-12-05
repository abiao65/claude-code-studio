# Plain-English check for anything Owner must read before deciding (a plan, a summary).
# Usage: /usr/bin/python3 -I plain_check.py <file> --page    (a one-page plan: also flags more than 300 words, the
# same four words said twice, and agent names and git words that a plain file may use). Also: [--block] checks only the part between the first two "---" lines.
# It flags: sentences over 25 words (GOV.UK: "Try to split up sentences that are over 25 words long"), words from
# the jargon list, and labels Owner was never taught. It prints counts and the offending text. Exit 1 = flags.
import re, sys

JARGON = [
    "top block", "hook", "log", "path-scoped", "frontmatter", "repo", "worktree", "branch", "merge", "commit",
    "stack mode", "pipeline", "harness", "subagent", "token", "context", "CLAUDE.md", "plan-critic", "qa-verifier",
    "security-reviewer", "fact-checker", "copy-reviewer", "cost-guard", "D1", "D2", "D3", "D4", "T1", "T2",
    "enforce", "mechanism", "baseline", "metric", "deprecat", "refactor", "regression", "artifact", "pilot",
    "test bed", "ledger", "sign-in flow", "endpoint", "runtime", "stage A", "stage E", "proposal file",
]
ALLOWED_IN_FILE_ONLY = {"CLAUDE.md", "plan-critic", "qa-verifier", "security-reviewer", "fact-checker", "copy-reviewer",
                        "cost-guard", "pilot", "log", "commit", "merge", "repo", "branch", "ledger"}

path = sys.argv[1]
text = open(path).read()
block_only = "--block" in sys.argv
if block_only:
    parts = text.split("\n---\n")
    text = parts[1] if len(parts) > 2 else text

text = re.sub(r"(?m)^\s*\|[\s:|-]+\|\s*$", "", text)       # a table's ruler line is not prose
text = re.sub(r"(?m)^(\s*\|.*\|)\s*$", r"\1\n", text)       # each table row is read on its own, not as one long sentence
plain = re.sub(r"`[^`]*`", " ", text)                 # file names and commands in backticks are not prose
plain = re.sub(r"https?://\S+", " ", plain)
plain = re.sub(r"[*_#>|]", " ", plain)
sentences = [s.strip() for s in re.split(r"(?<=[.?!:;])\s+|\n\s*\n|\n- ", plain) if s.strip()]
long_ones = [s for s in sentences if len(s.split()) > 25]
found = []
for j in JARGON:
    if not block_only and "--page" not in sys.argv and j in ALLOWED_IN_FILE_ONLY:
        continue   # the page Owner reads names no agents and no git words (studio v6, 18 Nov 2026)
    if re.search(r"(?<![A-Za-z])" + re.escape(j) + r"(?![a-z])", plain, re.I if j.islower() else 0):
        found.append(j)
# Count the words a reader reads: list markers ("-", "1.") and bare symbols are not words.
words = len([w for w in re.sub(r"(?m)^\s*(-|\d+\.)\s+", "", plain).split() if re.search(r"[A-Za-z0-9]", w)])
print("words:", words, "| sentences:", len(sentences), "| longest:", max(len(s.split()) for s in sentences))
print("sentences over 25 words:", len(long_ones))
for s in long_ones:
    print("   -", " ".join(s.split())[:160])
print("jargon found:", found if found else "none")
# Each thing once (Owner, 12 Nov 2026): the same four words in a row should not appear twice on a page.
toks = re.findall(r"[a-z0-9']+", plain.lower())
grams = {}
for i in range(len(toks) - 3):
    grams.setdefault(" ".join(toks[i:i + 4]), []).append(i)
repeats = sorted(g for g, pos in grams.items() if len(pos) > 1 and "--page" in sys.argv)
if "--page" in sys.argv:
    print("said twice:", repeats if repeats else "nothing")
    found = found + repeats
too_long = "--page" in sys.argv and words > 300      # one page: Owner, 12 Nov 2026
if "--page" in sys.argv:
    print("one page (300 words or fewer):", "no, %d words" % words if too_long else "yes")
sys.exit(1 if (long_ones or found or too_long) else 0)
