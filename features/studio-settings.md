# Chrome, desktop control, scheduling and settings tools ask first; no chat can switch every check off

Definition: [Chrome, desktop control, scheduling and settings tools ask Owner first](README.md#chrome-desktop-control-scheduling-and-settings-tools-ask-owner-first); [No chat can switch every check off](README.md#no-chat-can-switch-every-check-off).

Settings in `~/.claude/settings.json`, from the studio review (Owner, 20 Nov 2026: "Yes, build"; plan:
`/Users/you/Summercloude/Exploration/studio-v6/studio-review/DETAILS.md`, step 1, items 2, 3, 4, 6). The
review found that Claude in Chrome (Owner's real Chrome, with his sign-ins), desktop control, scheduled tasks and the
app's settings tool ran without asking, and that auto mode blocks by default only Chrome actions "that could send page
content, cookies, or credentials off-origin" (Claude Code's permission-modes page).

**State: asking rules live and proved 20 Nov 2026; "no chat can switch every check off" building (not proved).**
Live, a Chrome call reached Owner's prompt, recorded as decided by a user-settings rule. Switching a desktop chat to
bypass mode after the setting still showed Owner an approval card (he denied it). Claude Code's settings reference says
the key makes Claude Code reject `--dangerously-skip-permissions` and an agent file's own bypass mode; it says nothing on
the desktop app's mode switch. Picture: none.

## Sub-features

- **Ask first**: the Chrome tools that act (click, type, navigate, fill forms, run page scripts, upload, open tabs,
  batches); the desktop-control tools that act (click, type, keys, drag, menus, open apps, batches, teaching) and the
  clipboard; creating, changing, running or deleting a scheduled task; cloud routines (`RemoteTrigger`); the app's
  settings tool; a message to another chat. Since 22 Nov 2026 every Claude in Chrome tool asks, the ones that only
  read included, as the approved plan's rule says.
- **No bypass mode**: `permissions.disableBypassPermissionsMode: "disable"`.
- **Secret files**: Read and Edit deny rules mirror the secret-file guard's list, so Claude's own tools can't open or
  write them; Claude Code applies Read rules to `cat`, `head`, `tail`, `sed` and `tee` too.
- **Saved approvals re-checked**: `autoMode.classifyAllShell: true`, so in auto mode saved "always allow" shell answers
  go through the classifier.
- **The hard rule in auto mode**: `autoMode.hard_deny` names pushes (except the two exact studio backup commands),
  deploys, App Store uploads, publishes, purchases and paid API calls; "hard_deny rules block unconditionally" (auto-mode-config page). A prompt Owner approves is decided
  before the classifier runs, proved live 20 Nov 2026.

## How a user gets to it

- They apply by themselves in every chat on this Mac.

## How to try it

- In any chat, ask Claude to open a new tab in Claude in Chrome. Look for a permission prompt; answer No.
- Open the permission-mode menu in a new chat. Look for whether "Bypass permissions" is offered (the open check above).

## Gotchas

- `.key` in the deny list also covers Keynote files, and `Secrets.swift` can no longer be written by Claude: Owner
  creates it, or a starter kit writes an example file that he fills in.
- Check that the `claude` command on your PATH is new enough for `onFailure` (the hooks page names the version); an
  older one may let a failing guard through.
- Turn off "Allow bypass permissions mode" in the desktop app's settings (https://code.claude.com/docs/en/desktop). Deny rules and explicit ask rules still apply in that mode
  (https://code.claude.com/docs/en/permission-modes). Read 25 Nov 2026: a hook's "deny" blocks in that mode too
  (https://code.claude.com/docs/en/hooks-guide); no page says whether a hook's "ask" still prompts in it, and the guards' holds
  on pushes, deploys and the decided list are "ask".
