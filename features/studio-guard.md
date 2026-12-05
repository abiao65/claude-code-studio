# Pushes, deploys, uploads and paid calls wait for Owner however worded; commits are scanned; checkers are fenced

Definition: [Checkers have no edit tools and only report; a fence refuses their accidental writes, installs and pushes (a boundary only after the sandbox trial)](README.md#checkers-have-no-edit-tools-and-only-report-a-fence-refuses-their-accidental-writes-installs-and-pushes-a-boundary-only-after-the-sandbox-trial); [Pushes, deploys, uploads, purchases and paid calls wait for Owner's OK at a prompt, in every wording the guard can read; what it can't see is left to auto mode's rule](README.md#pushes-deploys-uploads-purchases-and-paid-calls-wait-for-owners-ok-at-a-prompt-in-every-wording-the-guard-can-read-what-it-cant-see-is-left-to-auto-modes-rule); [Claude's Read and Edit tools can't open secret files, the usual shell readers are refused, and every commit is scanned for secrets](README.md#claudes-read-and-edit-tools-cant-open-secret-files-the-usual-shell-readers-are-refused-and-every-commit-is-scanned-for-secrets).

Before every shell command in every chat, Claude Code runs the studio guard
(`/Users/you/Summercloude/claude-agents/tools/studio_guard.py`, a PreToolUse hook on `Bash|Monitor` in
`~/.claude/settings.json`, timeout 20 seconds, `onFailure: "block"`). It backs Owner's rules "Nothing is pushed without
Owner's OK" and "Anything that needs to spend money requires Owner's explicit permission first". Why a guard: Claude
Code's auto-mode page says "By default in auto mode, Claude can push to the repository you're working in … without a
prompt", and an ask rule only matches the command's words ("`git -C <dir> push` … doesn't match the rule"). Behind it,
`autoMode.hard_deny` blocks the same actions in auto mode, with one exception (the two exact studio backup commands,
see [backup-push.md](backup-push.md)), for the forms the guard cannot see (scripts, make files, aliases). Approved by Owner, 20 Nov 2026: "Yes, build" (plan:
`/Users/you/Summercloude/Exploration/studio-v6/studio-review/PLAN.md` and `DETAILS.md`, step 1, items 1, 5, 7).

**State: live since 20 Nov 2026.** Proved that day: 134 test cases pass; a replay of the studio chat's 992 commands asked
only for its 5 real pushes and 2 edits of the guard itself; live, a reworded push reached Owner's prompt and, approved,
went through despite hard_deny; a commit holding a made-up Stripe-shaped key was refused naming only the file and line.
Judged by security-reviewer and qa-verifier (see the review folder for their reports). Picture: none (no screen).

## Sub-features

- **Waits for Owner**: a git push in any wording (`bash -c`, `/usr/bin/git`, `git -C`, `git -c`, `eval`, `xargs`,
  `find -exec`, `$( )`, backticks, a heredoc fed to a shell, a variable holding `git`, an alias it doesn't know, inline
  Python or Node that starts a process, and since 23 Nov 2026 a command inside `<( )` or `>( )` or after `coproc`); a Cloudflare deploy, remote change or secret; `npm publish` and scripts named
  deploy, upload, release, publish or ship; App Store uploads (`altool`, `notarytool`, Transporter, `-exportArchive`);
  `gh`; fastlane; EAS; hosting deploys; and any call to a paid or production API host (the list in `PAID_HOSTS`,
  reviewed by cost-guard on 20 Nov 2026, with regional forms such as `eu.api.openai.com`).
- **Commits scanned**: a `git commit` that would add a secret file (environment files except examples, local Worker
  variables, the iOS secrets file, key and certificate files, `.netrc`, `.npmrc`) or a key-shaped value (Anthropic,
  OpenAI-style, Stripe, AWS, GitHub, Slack, Google, private keys, JWTs, passwords in web addresses, long random strings)
  is refused, naming the file and line, never the value. `-a`, `-am` and named paths are scanned too.
- **The checker fence**: the seven checkers (qa-verifier, cost-guard, security-reviewer, plan-critic, copy-reviewer,
  fact-checker, app-review-specialist) write only in scratch folders (`/tmp`, `/private/tmp`, `/var/folders`, a
  scratchpad, a `mktemp` folder); never change a real git repository; never send data to the web (only GET, HEAD and
  OPTIONS, or anything to localhost); never use the Keychain (reading certificates and profiles is fine), stored git
  logins, `osascript`, `launchctl` changes, installs, `gh`, or Cloudflare commands other than reads.
- **What Owner decided** (24 Nov 2026, "Yes, build now"; a new list or line too: 25 Nov, "Yes, ask me"): a commit that changes,
  moves, removes or adds a line of a repository's `features/DECIDED.md`, or brings a new list, waits for Owner: changes old to
  new first, across every list, then what is added, each with his words; a word shaped like a secret is never shown. Up to 300
  characters of a cell and 6,000 in all are shown; past that the prompt says so first ("NOT SHOWN WHOLE"). Where a repository has that list, a command that may change files and commits them in one go is refused, so
  the chat commits on its own; where it has none, only when the command names the list or copies one (`cp`, `mv`,
  `ditto`, `ln`, `install`, `rsync`, `tar`, `git mv`, as far as their words and the disk show). A commit that names its
  repository by `--git-dir`, `--work-tree` or a `GIT_` variable is refused everywhere.
- **The backup fence**: no agent of any kind runs the studio backup; it may read the script with plain readers
  (23 Nov 2026, see [backup-push.md](backup-push.md) for what it can't read).
- **Fails closed**: bad input or an error inside answers "ask"; the hook's `onFailure: "block"` covers a crash.

## How a user gets to it

- It runs by itself before every shell command, in the main chat, started chats and every agent.

## How to try it

- **The tests**: `/usr/bin/python3 -I /Users/you/Summercloude/claude-agents/tools/test_studio_guard.py`. Look
  for "1108 cases, FAILS 0" (25 Nov 2026); `test_folder_guard.py`: "62 cases, FAILS 0".
- **A reworded push** in a throwaway repo whose remote is a local folder: `G=git; $G -C <repo> push`. Look for a prompt
  naming "a git push"; answer No and look for nothing pushed.
- **A commit scan**: in a throwaway repo, stage a file holding a made-up key built at run time and commit. Look for
  "Commit refused: <file> line <n>" and no value in the message.
- **The replays**: `replay.py` and `replay_checkers.py` in
  `/Users/you/Summercloude/Exploration/studio-v6/studio-review/build/`.

## Gotchas

- Unsourced numbers, picked while building: 12 folders scanned for one commit before it is put to Owner (23 Nov 2026); a "long random string" is 32 or more characters with upper and lower case
  and digits and an entropy of at least 4.3 bits a character; a diff over 8 MB is put to Owner instead of scanned; the
  hook's timeout is 20 seconds. They held on the tests and replays above; Owner has not accepted them.
- The checker fence was planned as a list of allowed commands per checker. Mining 3,459 past checker chats showed
  qa-verifier alone used 426 different command starts, many of which run any code (`python3 -c`, `node -e`,
  `bash -c`), so a list would not hold and would break real work; the fence blocks what a checker must never do
  instead. Replayed over about 36,000 past checker commands, it refused 0.76%, mostly writes outside a scratch folder.
- Not seen: code inside scripts, and anything a command builds or hides at run time. Auto mode's hard_deny is the
  backstop there, and only in auto mode.
- Quotes inside quotes inside `$( )` can't be read by the guard's reader; a checker's command like that is refused
  with a request to write it more simply, and the main chat's is put to Owner only if it names a risky action.
- Since 22 Nov 2026 (security-reviewer's findings of that day) the fence also counts the sources of a move or a link
  as written, and refuses a write to a file with a second hard link; the secret-file hook (now
  `~/.claude/hooks/block_secret_files.py`) reads wildcards, split quotes, braces, variables and joined strings that
  spell a secret name, also checks the Monitor, Artifact and SendUserFile tools, and refuses a call it can't read.
  Tests: `test_studio_guard.py` (1108 cases on 25 Nov 2026) and `Exploration/studio-v6/studio-review/build/test_secret_hook.py` (53).
- It is a text check: scripts and disguised commands are out of its reach. Both hooks are tripwires, not a boundary;
  the boundary is the sandbox, the row "A sandbox trial".
- A folder change inside `( )`, `$( )` or `<( )` ends with it, and `popd` goes back, so the commit scan looks where the
  commit runs (security-reviewer, 23 Nov 2026; for under an hour that day, from after 16:05 to 17:01, the guard followed `pushd` but not `popd`).
- A commit is scanned in every folder its command has been in (23 Nov 2026), so a `cd` that fails or does not last can't
  move the scan away. In the other folders it reads what is staged; what the command would stage itself is read there
  only when a folder it goes to isn't there.
- security-reviewer passed the guard fixes on 23 Nov 2026 (9fd04e4), with these left as Low: `git commit -am` or a named
  file, after a `cd` to a clean folder, is refused when the starting repository has a changed file that looks like a key,
  and the message does not name the folder; a key in an untracked file can be missed when `git add` and `git commit`
  follow a `cd` that did not last; more than 12 folders asks. Compared on past commands with
  `Exploration/studio-v6/studio-review/build/replay_compare.py`: 5,123 main-chat answers unchanged, 8 of 72,045 checker
  answers changed (5 now refused; the 3 now allowed were read and are right).
- Until 23 Nov 2026 a long hyphenated web address could hang the paid-host check past 8 seconds (the hook's limit is 20
  seconds; a timeout blocks the call, because the hook sets `onFailure: "block"`: "To block the call when the hook times
  out, set `onFailure: "block"`", https://code.claude.com/docs/en/hooks, read by security-reviewer 23 Nov 2026). The
  pattern is now quick (0.6 seconds at most on 50,000 odd characters), and it passed the reviewer; 3 tests failed before.
  Slowest ordinary shape timed: a `python3 -c` of 1,200 lines, 1.9 seconds (`build/time_guard.py`).
- The secret-file hook crashes, and so blocks the call, on a backwards bracket range in a command such as a Python
  slice (found 23 Nov 2026, not fixed: it needs its own security check).
- The secret-file hook also refuses a shell command whose words name a secret file, even to exclude it; write such
  scripts with the file tools and run them by path.
- **24 Nov 2026, found by QA and security-reviewer, fixed that day:** until then a push, deploy, publish or upload got no prompt
  when it stood straight after `if`, `elif`, `while` or `until`, inside a quoted setting (`OUT="$(...)"`), inside quoted backticks
  or an unquoted heredoc body, or after a `#` inside a word on the same line; a commit there got no secret scan. Both guards now
  read them. A command that changes folder inside a condition is read both ways.
- **25 Nov 2026, found by security-reviewer, fixed that day:** until then a push, deploy or commit got no answer when its program
  was written in other letters (`GIT push`, zsh's `=git`, `git-commit`), because the Mac's disk ignores letter case; and the secret
  scan missed a new file above the current folder, one with an accented or Chinese name, text over 1 MB, an ignored folder forced
  in, a file git is told not to look at, and a repository made and committed in one command. Only the shell's own `cd`, `pushd`,
  `popd` and `chdir` now count as a folder change.
- **25 Nov 2026, found by qa-verifier, fixed that day:** until then `<<word` inside quotes (`grep '<<EOF' a.sh`), a comment or a sum
  hid every later line of the command from both guards. Where heredocs can be found in two ways, by the line alone and as a shell
  does, the command is read both ways and both count. A heredoc's body is read as a script when its command, what it is piped to,
  or the group, loop or function it feeds runs a shell.
- Some ways of staging files are not scanned for secrets; the scan stops honest mistakes, not a determined program.
- The decided list's guard stops honest mistakes; a program running as Owner can still commit the list.
- In a replay of 837 past commit commands as if every project had a list, 120 would be refused once and split by the chat.
