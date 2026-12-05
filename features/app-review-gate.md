# Notes and replies wait for an App Review check, and known requests to Apple are stopped

Definition: [Notes and replies wait for an App Review check, and known requests to Apple are stopped](README.md#notes-and-replies-wait-for-an-app-review-check-and-known-requests-to-apple-are-stopped).

Review notes and every reply to App Review reach Owner to paste only after the App Review checker has read that exact
text. The check also stops sentences that ask Apple to bend a rule: asking what Apple will accept, asking approval on
our terms, or promising a later change. Owner, 19 Nov 2026: "apple's review process is rather rigid and we have to
follow their rules and not asking them to adapt to our requests"; he chose both parts ("Both.") the same day.

**State: live since 19 Nov 2026.** Proved that day: the check's self-test (198 cases), a copy of Easy Keyboard's
notes, the command line on scratch replies, and the qa-verifier's own cases (PASS). Picture: not taken; it is a
command-line check.

## Sub-features

- **The gate.** The record (or the reply file) has an App Review check table. Its bottom row holds the checker's
  VERDICT line, the date, a fingerprint of every text to paste, and where its report is. The check prints the texts
  to paste only when that row says READY or READY WITH RISKS and its fingerprint is that of the texts now; any change
  to any text needs a new read. Failure key: `no-app-review-check`.
- **The request check.** The review notes (the app's and each purchase's) and each reply are read sentence by
  sentence for the three kinds of request. Failure key: `asks-apple`.
- **Replies.** A reply is drafted in `Store/submissions/<version>/reply-<date>.md`, from
  `claude-agents/reference/submission-reply.md`, and checked with `--reply`.
- **Overrides.** Owner's own words in the file's Overrides table. An override of the gate names the fingerprint, so
  it covers only that exact text.

## How a user gets to it

- Before anything is pasted into App Store Connect, the submission check runs on the record
  (`claude-agents/reference/submission-process.md`, the steps table).
- After a rejection, any reply is drafted in a reply file and checked with `--reply` (part D).

## How to try it

- **The self-test.** `/usr/bin/python3 -I /Users/you/Summercloude/claude-agents/tools/submission_check.py --self-test`.
  Look for the lines that start "asks Apple", "a fact", "no App Review check row", "a verdict of" and "a reply", and
  "self-test PASS" at the end.
- **A reply that asks Apple.** Copy `reference/submission-reply.md` to a scratch folder, put "Could you please approve
  this submission on that basis?" in its Reply box, and run the check with `--reply <that file>`. It exits 1, names
  the sentence as `asks-apple`, and prints nothing to paste.
- **The gate.** Replace that sentence with a fact, run `--fingerprint --reply <that file>`, and add its row at the
  bottom of the App Review check table with READY and a report location. `--reply` then exits 0 and prints the reply.
  Change one word and run again: it exits 1 ("the texts changed since").

## Gotchas

- It stops known wordings and close ones. On ten sentences written after the list, it stopped 0 of 5 new requests,
  and it can't tell an argument for our plan from a fact: those are the App Review checker's to catch
  (`Exploration/studio-v6/review-notes-check-fresh-test.py`).
- One known false alarm: "we will reset the demo account before release". Reword it, or override it.
- The gate can't stop a verdict typed in without a run, or a checker misled by its brief.
- A reply typed straight into App Store Connect is never checked.
- Records made before 19 Nov 2026 (Easy Notes 1.1, iPhone and Mac) have no checker row, so a re-check fails
  `no-app-review-check` until the checker reads them and its row is added, or Owner overrides it.
- English only: every review note on file is in English.
- The check also refuses what differs from Owner's list, key `decided` (24 Nov 2026): the name in each language the list covers, the
  English subtitle, the app's price and each purchase's price, against `features/DECIDED.md` as last committed. A missing list or line
  fails until the version is live. It is never overridden. First app list: Easy Keyboard, 25 Nov 2026 ("Lines OK"; `release-1.0`
  81ba6f0). Its 1.0 record passes; in a throwaway copy a changed Japanese name, UK subtitle, app price and purchase price were each refused.
