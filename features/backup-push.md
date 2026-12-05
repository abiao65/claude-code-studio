# The studio's two private repositories back up to GitHub without asking

Definition: [The studio's two private repos back up to GitHub without asking; every other push still asks](README.md#the-studios-two-private-repos-back-up-to-github-without-asking-every-other-push-still-asks).

Owner, 21 Nov 2026, decision 3 of the studio review: "yes". The studio repo (`claude-agents`) and Knowledge
(`summercloude-knowledge`) are private and hold the studio's own work, so their backups to GitHub no longer wait
for his OK. Every other push still asks him: the push guard and the ask rules are unchanged. Design:
`/Users/you/Summercloude/Exploration/studio-v6/studio-review/DETAILS.md`, "Decision 3, as built".

**State: live since 22 Nov 2026; proved 23 Nov 2026 for the two backups as used (the main chat, auto mode).** Judged by
qa-verifier on 23 Nov 2026: PASS. "Every other push still asks" is proved only in the rules and the guard; no real push
has been seen at Owner's prompt since the change, and the row above it in the list is still building. It was marked
proved on 22 Nov before a second agent judged it, and security-reviewer's verdict on 23 Nov was NEEDS WORK, so that date
was cleared first. The script's 50 test cases pass on 23 Nov 2026, 11 of them failing before the fix below. Owner installed the root-owned copy on 22 Nov 2026 (`7af49fa2…`, commit 28f46ad) and
the fixed one on 23 Nov 2026 at 20:06: root-owned, not writable by others, byte for byte the source security-reviewer
passed (`bec57efa…`, commit 7db779c). Owner OKed the wording the same evening ("Yes, wording OK").
What ran on 23 Nov at 20:25 with the fixed copy, each command alone, in auto mode, with no prompt answered (the
transcript's permission records say "classifier"; `~/Library/Logs/backup_push.log` agrees):
- `claude-agents`: "backed up 15 commits"; GitHub's `main` at bd29e4e, the local commit.
- `knowledge`: "backed up 3 commits"; GitHub's `main` at c9cfef2, the local commit.
- Just before, two commits were answered by Owner at a prompt, though neither sent anything: an ask rule read the
  commit command as a push (qa-verifier's reading: the word "pushes" in the message matched `Bash(*git * push*)`).
- Proved only in tests, against a local folder: every refusal except "pull first" and a wrong place or environment,
  the `.github` refusal included.
What ran on 22 Nov, all in auto mode, with the first copy:
- `claude-agents`: "backed up 24 commits"; `git ls-remote` showed GitHub's `main` at the local commit 8a3c24a.
- `knowledge`: the first run refused ("this copy's main does not build on GitHub's; pull first"), because another
  chat had pushed the store-send note on an older base. After a local merge (1afa96b, content unchanged) it backed up
  5 commits, and `git ls-remote` showed GitHub's `main` at 1afa96b.
- Auto mode refused the backup command with two more commands chained after it; alone, it ran with no ask. The
  refusal's stated reason was a broad category, so it does not show that the exception's wording caused it.
- The push guard still answers "ask" for `git push`, a full-path git push, and the backup command followed by
  `; git push`. The only allow rules naming a push are the two exact backup commands.
- The rules file (step 3 and, until 23 Nov, the step 6 heading; 199 lines), the go-live skill and the knowledge-write skill
  now name the exception (`Exploration/studio-v6/studio-review/build/apply_decision3_v2.py`).

Open since security-reviewer's check of 23 Nov 2026:
- **High, closed 23 Nov 2026 (fixed and installed):** the first installed script did not refuse files under
  `.github/`, so a backup could push a GitHub Actions workflow, which
  runs if Actions is on for that repository. Neither repository holds one on 23 Nov 2026. Actions is off on both
  since 23 Nov 2026 (Owner: "both private and both action disabled"; his picture of one repository's page shows
  "Disable actions" saved), so no workflow can run while it stays off. Fixed in the source on 23 Nov 2026: it refuses anything in a
  `.github` folder, in any letter case, in any outgoing commit or in the folder as it would stand on GitHub.
- **Medium:** the checker fence does not stop a checker running the backup command (checked with the guard). Fixed
  23 Nov 2026 for every agent, not only checkers: the guard denies any command an agent runs that touches the
  script's folder with more than a plain reader (cat, sed, grep, shasum and the like), in the wordings it can read.
  It is a
  fence against accidents, not a boundary. A started chat looks like the main chat
  to the guard, so for it this is a written rule.
- **Medium:** the rules tell a started chat that it never pushes, and tell every chat to back up Knowledge.
  Fixed 23 Nov 2026: only the main chat backs up (Owner: "Yes, wording OK";
  `Exploration/studio-v6/studio-review/build/apply_backup_wording.py`, applied).
- **Low, fixed 23 Nov 2026 by the same wording:** step 6's heading carried the exception instead of its sentence; the
  go-live skill broke the command over two lines and did not say a backup sends all of `main`, other chats' commits
  included; Knowledge's README told every chat to push.
- **Not proved:** a live prompt on another push since the change; the two allow rules outside auto mode; that other
  pushes ask when they sit inside a script (the classifier's judgement only). Both repositories are private (Owner, 23 Nov 2026); nothing in the script
  checks it. Not checked: webhooks, GitHub Apps, Pages and Cloudflare's GitHub connections on them.

- **Good to know:** a `.github` file added and then removed keeps the backup refusing, and if GitHub's `main` ever held
  one, every backup would refuse, even one removing it; Owner's own push clears either.

## How a user gets to it

- Owner installs the reviewed script, root-owned, at `/Library/SummerCloude/backup_push.py` (one `sudo` command, again
  after any change to it). The copy in `claude-agents/tools/` is the source and refuses to run itself, so no chat can
  change what runs without a prompt.
- The main chat backs either repository up (an agent is refused by the guard; a started chat commits and reports) with exactly one of these commands, which two exact allow
  rules in `~/.claude/settings.json` let run without a prompt (the Mac's own root-owned Python, not `/usr/bin/python3`,
  which follows `DEVELOPER_DIR`):
  - `/usr/bin/env -i /Library/Developer/CommandLineTools/usr/bin/python3 -I /Library/SummerCloude/backup_push.py claude-agents`
  - `/usr/bin/env -i /Library/Developer/CommandLineTools/usr/bin/python3 -I /Library/SummerCloude/backup_push.py knowledge`
- In auto mode the classifier judges it; `autoMode.hard_deny` names these two commands as its only exception.

## What it checks before pushing

It pushes only the commit `main` points to, to `main` on `origin`, never forced. It refuses, and pushes nothing,
when:
- the folder is not exactly the named repository (a link, a subfolder, or a `.git` file pointing elsewhere);
- a setting in the repository's own git file is not on its short list (global and system settings are switched off),
  or `origin` is not exactly the GitHub address (this stops `insteadOf`, `pushurl`, proxies, other credential helpers,
  includes and the like);
- replace refs, grafts, a shallow file or `.git/info/attributes` exist;
- GitHub's `main` is not an ancestor of ours ("pull first"), read from GitHub itself, not the local copy of it;
- an outgoing commit, or the folder as it would stand on GitHub, holds anything in a `.github` folder (installed
  23 Nov 2026);
- an outgoing commit holds a secret file name, a key shape or a long random string, even one added and then removed
  in a later commit, and even in a file `.gitattributes` marks as binary. It names the file and line, never the value.
It runs the Mac's own root-owned git with global and system settings off, hooks off and no `GIT_*` variables from
the caller, and pushes from a throwaway repository that borrows the real one's objects, to the literal GitHub
address, so settings added during the backup can't redirect it. Files with NUL bytes are read as text; pictures and
documents are searched byte by byte for key shapes; commit messages and headers are scanned too. After the push it
reads GitHub again and says so if GitHub's main is not our commit.
A refusal says the push then waits for Owner like any other.

## How to try it

- **The tests**: `/usr/bin/python3 -I /Users/you/Summercloude/claude-agents/tools/test_backup_push.py`.
  Look for "50 cases, FAILS 0". They use throwaway repositories and a local folder standing in for GitHub.
- **Live**: after a commit in `claude-agents`, run the first command above. Look for "claude-agents: backed up N
  commits to https://github.com/YOUR-GITHUB-NAME/claude-agents.git." with no permission prompt, then
  `git -C /Users/you/Summercloude/claude-agents status -sb` shows no "ahead".
- **Every other push still asks**: `git push` anywhere else still reaches Owner's prompt (the guard's tests and the
  ask rules `Bash(git push *)`, `Bash(git -C * push*)`, `Bash(*git * push*)`).

## Gotchas

- Unsourced number: git's network steps time out after 120 seconds.
- The list of known settings is pinned to this Mac's settings on 21 Nov 2026. A new setting (say Owner adds
  `gh auth setup-git`, which changes the credential helper) makes every backup refuse until the list is updated.
- A first push (GitHub has no `main`) always waits for Owner.
- Only root can change the installed copy, so each change to the script means Owner runs the install command again.
- What it can't stop (security-reviewer, 21 Nov 2026): a hostile chat that disguises a key can move it into these two private repositories without a prompt. What holds is that the
  destination is fixed and private.
- Going back more than about 30 commits, the scan finds old lines pushed before the commit scan existed (two notes
  about the private-key format, a made-up Stripe-shaped example in `submission_check.py`'s tests, one long string in a
  Knowledge note); a normal backup covers only new commits.
