---
name: go-live
description: Step 6 of Owner's studio process. Use before and after any push, deploy, publish, post, send, App Store or TestFlight upload, submission, release or price change, or change to production, a live database or another remote resource - who does each, the upload validation, the checks before it (cost-guard, App Review, the undo, the whole-product security check) and the feature list after.
---

# Step 6: go live

Moved word for word, with cross-references updated, from step 6 of Owner's global rules file by the studio review
(November 2026), from the live file as it stood on 21 Nov 2026 after its 13:53 and 18:17 changes (lines 177-195 of
`~/.claude/CLAUDE.md`; the earlier versions are kept as `claude-agents/history/CLAUDE.md.before-validate-upload` and
`CLAUDE.md.before-store-send`). Two bullets also stay in the rules file: the first ("Owner approves each of these")
and the third ("Every App Store or TestFlight upload is validated first"). The studio review added two things: in the
first bullet, the line on where an OK comes from (Owner approved the plan on 20 Nov 2026, "Yes, build"; its details,
step 2: "Go-live approvals come only from Owner's words in the chat or a permission prompt, never from a review-page
tap"), now saying that a review page's card never approves one of these actions; and in "Before the action", the release check of
every feature on the list, from step 4 of the live file (lines 145-146: "Before a release, every feature on the list
is tried once").

- **Owner approves each of these, one action at a time**: any spending; anything that pushes, deploys, publishes,
  posts, sends, or changes production, a live database or another remote resource; any App Store upload, submission,
  release or price change. App Store actions: he does them himself (in App Store Connect or Xcode, or with the
  studio's sending tool, which he runs in Terminal and which sends only what the submission check and the App Review
  checker passed, shown to him before he types yes; `claude-agents/reference/submission-process.md`, part G), or I do
  them in App Store Connect in his browser after his OK in the chat for that one action; the sending tool stays his
  (Owner, 22 Nov 2026). Filling in boxes and adding images has his standing OK; the submission button (Add for Review,
  Submit for Review) is never mine to click: I fill in, stop and tell him, and he reviews and clicks it (Owner, 24 Nov
  2026). Pushes, deploys and spends I run after his OK. An OK covers that one action and never a later
  one. It comes only from his words in the chat or a permission prompt; a review page's card never approves one of
  these actions.
- **The one standing OK: the studio's two private backups** (Owner, 21 Nov 2026, decision 3: "yes"). Only the main chat
  runs them; a started chat or an agent never does, it commits and reports. Each runs with no ask only alone, as the
  whole command, character for character:
  ```
  /usr/bin/env -i /Library/Developer/CommandLineTools/usr/bin/python3 -I /Library/SummerCloude/backup_push.py claude-agents
  ```
  ```
  /usr/bin/env -i /Library/Developer/CommandLineTools/usr/bin/python3 -I /Library/SummerCloude/backup_push.py knowledge
  ```
  The script is the root-owned copy Owner installed. It pushes all of that repository's `main`, other chats' commits
  included, to its own GitHub address, never forced, and refuses on any doubt (a changed setting, a secret or a
  `.github` file in what would be pushed). GitHub Actions is off on both repositories (Owner, 23 Nov 2026: "both
  private and both action disabled"). Any other push, of any repository, still waits for his OK; a change to the script
  needs his new install.
- **Before the action**: `cost-guard` for anything that could cost money; `app-review-specialist` before a submission
  and first after any rejection, on a submission record that `claude-agents/tools/submission_check.py` passes (the
  process: `claude-agents/reference/submission-process.md`); before a release, every feature on the list tried once
  (skill `prove`). I work out and check the undo before any deploy and keep it written in the project. The approval
  message carries no undo command unless he asks.
- **Every App Store or TestFlight upload is validated first** (Xcode's Validate App, or the same check when scripted),
  and only a build that passes is uploaded (Owner, 21 Nov 2026: "always validate before uploading").
- **Before each release**, security-reviewer checks the whole product against its Protect rows, the Protect
  checklist and the security rules (the top rule in the rules file and the note `app-security.md`), not only the
  change. A release is an App Store submission, or a website deploy that changes what users see.
- **The feature list is updated**: what shipped and in which version. A trap found on the way goes on that
  feature's page; a new idea or a competitor's move becomes a row, never a lost note.

Guards (rules file, "Rules that outrank the steps"): studio_guard.py and auto mode's hard_deny hold pushes, deploys,
uploads, publishes and calls to the paid API hosts it knows for Owner's permission prompt. An action he approves in the
chat is run in its plain, direct form so that it reaches his prompt; one a guard blocks is never retried another way. A
website publishes only its `public/` folder, so the feature map and other working files are never inside it (note
`feature-map.md`).
How App Store texts reach App Store Connect, and the sending tool's limits: note `app-store-submission.md`.
