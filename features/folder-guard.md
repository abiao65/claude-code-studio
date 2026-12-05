# A guard refuses anything new loose in Summercloude or the home folder, and asks before a new project folder

Definition: [A guard refuses anything new loose in Summercloude or the home folder, and asks before a new project folder](README.md#a-guard-refuses-anything-new-loose-in-summercloude-or-the-home-folder-and-asks-before-a-new-project-folder).

Before any chat writes a file or runs a shell command, Claude Code runs the guard
(`/Users/you/Summercloude/claude-agents/tools/folder_guard.py`, a PreToolUse hook in
`~/.claude/settings.json`, timeout 10 seconds). A new file loose in `/Users/you/Summercloude`, or anything
new loose in the home folder, is refused with the rule's reason, so the chat moves it into its project. A new
top-level folder in `/Users/you/Summercloude` makes Claude Code ask Owner first, since a new project needs
one. Anything inside a project folder, and any edit of a file that already exists, goes on as normal. It backs
Owner's rule (20 Nov 2026: "all project work must seat within the project folder, make this a global rule"; rules
file, Standing rules).

**State: live and proved since 20 Nov 2026.** qa-verifier passed it (37 test cases; a replay of the chat's 1,546
commands and writes stopped only the three real mistakes and two deliberate live checks; live, a loose file was
refused and a new top-level folder asked Owner). Owner approved it on the review page
(a private review page) (card "folder-guard"). It is installed and live. Plan and details:
`/Users/you/Summercloude/Exploration/studio-v6/folder-guard/`. Picture: none (it has no screen; the proof is
the test output and the chat record).

## Sub-features

- **The file tools**: Write, Edit and NotebookEdit, fully covered.
- **Shell commands** that name the path or set it in a variable earlier in the same command: making folders,
  copying, moving, linking, `install`, `rsync`, `tee`, cloning (with or without a target), `git worktree add`,
  `curl -o`, `unzip -d`, and saving a command's output with `>`. Backslash line breaks are joined; quoted text over
  several lines stays whole; heredoc bodies are skipped.
- **Not seen**: a path built from command output, a loop or a script. The written rule covers those.
- **Fails open**: if it can't read its input or hits an error, the call goes on and only the kind of error is
  logged to `tools/folder_guard.log`, never the command (the hooks page: a hook that fails lets the call go ahead).

## How a user gets to it

- It runs by itself in every chat on this Mac, the main chat, started chats and their agents alike.

## How to try it

- **The tests**: `/usr/bin/python3 -I /Users/you/Summercloude/claude-agents/tools/test_folder_guard.py`.
  Look for "37 cases, FAILS 0" (20 Nov 2026). The first case is the exact command that made the night folder,
  taken from the chat's record (`tools/folder_guard_night_command.txt`).
- **A loose file**: in any chat, ask Claude to write `/Users/you/Summercloude/zz-test.md`. Look for the refusal
  "Owner's folder rule: nothing new goes loose in /Users/you/Summercloude …" and no file made.
- **A new project folder**: ask Claude to make `/Users/you/Summercloude/zz-test`. Look for a question naming
  the folder; answer No and look for no folder made.
- **Honest work**: a write inside any project folder goes through with no question.

## Gotchas

- On 20 Nov 2026 the live question about a new folder reached Owner and was answered yes, so the test folder was
  made; it was removed afterwards. Answer No when testing.
- The first build misread `2>&1` as a folder named "2" and missed commands split over lines; the second agent
  found both, and tests now cover them.
- The secret-file guard also runs on shell commands: a command whose text names a secret file type is refused by
  that guard first, whatever this one says.
