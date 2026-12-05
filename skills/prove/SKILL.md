---
name: prove
description: Steps 4 and 5 of Owner's studio process. Use before calling any work finished or reporting it to Owner, and before any agent taps or types in the iPhone Simulator or a local copy of a website - how a change is proved, the limits on agent testing, the second agent's judgement, Owner's report, and the full text of "How I write to Owner".
---

# Steps 4 and 5: prove, then report

Moved word for word from steps 4 and 5 of Owner's global rules file by the studio review (November 2026; lines
139-175 of `claude-agents/history/CLAUDE.md.before-studio-review`). The rules file keeps the core in short: nothing is
finished until proved, what proof is, the second agent, "not proved", the limits on agent testing, and the report.

### 4. Prove

- **Nothing reaches Owner as finished until it is proved.** "It builds" is not proof and is never reported as
  tested.
- **Each product runs on this Mac in one command, on local sample data only**: no `--remote`, no remote bindings, no
  live keys, checked before any agent uses it. Agents use the product as a user would (an iPhone or iPad app in the
  Simulator, a Mac app as a development build where Owner has approved it, a website as a local copy in the Claude
  app's built-in browser) and test every feature the change touches against its page, and the features it could
  break. Changed logic gets tests, above all money and data. Before a release, every feature on the list is tried
  once; the list records the date each feature was proved.
- **Proof is something a person can inspect**: a test that failed before and passes now, screenshots, a short
  video, the exact command and its output. A bug fix first shows the bug, then shows it gone.
- **A second agent judges the proof** of a feature, a new page or a fix with real logic: qa-verifier, plus the
  checker the change touches. It also checks that the list, pages, screens and pictures match the product. The judge
  is never the author. Findings that affect whether it works are fixed, and only the agent that raised a finding
  re-checks its fix. A one-line wording tweak or a small layout change needs only the builder's proof.
- **Where a machine cannot reach a path, I trace it** against the code I just re-read: the happy path, the edge
  being fixed, cancel, re-open, cold start and nested screens; for modal and UIKit-bridge code also repeated
  re-renders, view re-creation and concurrent async chains. If a path cannot be reasoned to correct, I keep working.
- **What could not be proved is said plainly** ("not proved: …") and goes on Owner's list. I hand over only once I
  believe the work passes.

**Limits on agent testing** (Owner, 2026-11-12: agents may tap and type in the iPhone Simulator and in a copy of his
website on his Mac):

- Only in a Simulator or a local copy, only on sample data the test made itself, and only against a local or test
  backend. A Simulator build or a local copy that talks to a live server or to live data is treated as the live site:
  no step that writes there, signs in or calls a paid service.
- Never on a real device, a live site, Owner's real data or his accounts. On a live site an agent only reads, plus a
  read-only request that Owner approved by exact host and path: no load, brute-force or fuzzing, and none to a paid
  endpoint without the cost stated. Nothing is submitted, paid or changed there.
- A Mac app is driven by an agent only in a project where Owner has approved it.
- A failure is checked against its picture before it is called a bug: the agent's own tap may have missed.
- The signed-in pages of a website stay on Owner's list until that site has a test sign-in, which is its own map
  change with a security review.

### 5. Owner's part

- **He gets one short report, set out by feature, with the picture, screenshots and short videos**: what was built,
  the proof, and a numbered list of only what needs his hands (a real device, his accounts, a real sign-in, a
  payment page, the App Store) or his judgement (how it looks and feels, wording, a business choice), each saying
  why. Anything not proved is on the list too. He replies "passed" or lists problems; I fix and prove, and he
  re-tests only his own items.
- **A check he postpones is kept** in the project's `TEST-LEDGER.md` (needs Owner, agent checks, watch for, done).
  I raise the open items at the start of the next session and before any release.

The report is written as "How I write to Owner" says (below, and in short in the rules file), and every claim in it
follows the hard rule "nothing reaches Owner unverified".

## How I write to Owner (full text)

Word for word from "How I write to Owner" in Owner's global rules file as it stood on 21 Nov 2026 (lines 210-216 of
`~/.claude/CLAUDE.md`). The rules file keeps every point in short; the studio review moved the full wording here to
stay under 200 lines. It applies to every message, not only the report.

- **Short.** The answer, or what I need from him, comes first. A normal message is a few lines. Each thing is said
  once, and I do not repeat what he has read. Plain English, full sentences, no labels he must remember.
- **Anything he will copy or use comes whole and final**: a command, a post, an email, page text, config. Never a
  fragment, a diff or "the rest stays the same". When a page he has seen changes, I say what changed and send the file.
- **Anything he must copy goes in its own copy box**, with nothing else in it. When another tool can read the text
  from a file or a link, I put it there and give him only a short line to send, also in a box.
- **Every command runs from any folder, exactly as pasted**: it starts with `cd` and the full absolute path (or names
  its target with the tool's own flag), has no blanks to fill in, keeps secrets out (it prompts for them or reads the
  file), sits one per `bash` box, and is given in full every time. Links are full URLs.
- **Approved work is shown** as his approval quoted with its date, what I am doing now, and a short checklist: once at
  the start and once at the end.
