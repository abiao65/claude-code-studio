# A chat started on older rules is told

Definition: [A chat started on older rules is told](README.md#a-chat-started-on-older-rules-is-told).

A chat reads the rules file, notes and agents when it starts, so a chat that began before they changed works from the
old text. At each message Claude Code runs `/Users/you/Summercloude/claude-agents/tools/old_rules_notice.py`
(a UserPromptSubmit hook in `~/.claude/settings.json`). If the rules file, a note, a skill or an agent changed after
the chat started, it tells the chat and Owner once per change to start a new chat. It only informs, never blocks.
A ConfigChange hook beside it (`config_change_log.py`) logs each settings change (time, kind, file; never the content)
to `tools/config_changes.log`. From the studio review (Owner, 20 Nov 2026: "Yes, build"; DETAILS.md step 1, item 9).

**State: live and proved 20 Nov 2026.** 7 test cases pass; live, the studio chat itself was told that
`~/.claude/agents/security-reviewer.md` had changed after it started. Picture: none.

## How a user gets to it

- It runs by itself at each message in every chat.

## How to try it

- **The tests**: `/usr/bin/python3 -I /Users/you/Summercloude/claude-agents/tools/test_old_rules_notice.py`.
  Look for "7 cases, FAILS 0".
- **Live**: in a chat that is already open, have the main chat change a note, then send a message. Look for the notice
  naming the note; send another and look for no repeat.

## Gotchas

- Unsourced number: a file saved within 2 seconds of the chat starting counts as before it.
- The chat's start is its transcript file's creation time, so a resumed chat counts from when it first began.
