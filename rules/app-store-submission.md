---
paths:
  - "**/Store/**"
  - "**/fastlane/**"
  - "**/metadata.md"
  - "**/*AppStore*"
  - "**/*appstore*"
  - "**/*REVIEW-NOTES*"
  - "**/*review-notes*"
---

# App Store submissions — checked against the truth

Approved by Owner, 18 Nov 2026 ("Yes, all four"), after Easy Notes 1.1 was rejected twice because its listing said
"free" while the store charged US$8.99, on my advice. The whole process: `/Users/you/Summercloude/claude-agents/reference/submission-process.md`.

- **Apple's rules are fixed; we fit them** (Owner, 19 Nov 2026: "apple's review process is rather rigid and we
  have to follow their rules and not asking them to adapt to our requests"). A build or listing that breaks a
  guideline as written is changed before Submit, never sent with an explanation. The review notes say how to test
  and why. They never ask for an exception, promise a later change, or ask Apple to say what it will accept. "If any
  part is unacceptable, tell us which" is such a request, and the check stops the known wordings (`asks-apple`).
  A doubt about a rule is settled before Submit (rule questions, below), never left to the reviewer.
- **Every submission has a record** (`Store/submissions/<version>/<platform>.md`, from
  `claude-agents/reference/submission-record.md`), and the archive scripts refuse a build without one.
- **The check decides, not my memory**: `/usr/bin/python3 -I /Users/you/Summercloude/claude-agents/tools/submission_check.py --record <record>`.
  Texts reach App Store Connect only from its output on a pass, never from `metadata.md`: pasted from its boxes, or sent
  by the sending tool from its send set (`submission-process.md`, part G). It prints them only once the App
  Review checker has read those exact texts: its row in the record holds its verdict and the texts' fingerprint
  (`--fingerprint`). Owner submits only on a pass; anything else is his override, in his words, in the record, and is pasted by hand: the tool refuses a record with an override.
- **It runs again** straight after Submit, after Release, and after any price change or web page change that names a
  price. A false claim after Submit means Remove from Review.
- **The store as it is at review is the truth**: a promise in the review notes that something will change later never
  makes a claim true now.
- **Rule questions** go to the sealed researcher as neutral questions; "not found" is never permission.
- **After a rejection**: the App Review checker first, Apple taken as right, no reply that defends the plan. We change
  the app or the listing; a reply gives only the facts Apple asked for. It is drafted in `reply-<date>.md` beside the
  record (from `claude-agents/reference/submission-reply.md`) and reaches Owner only in the box `--reply` prints.
  An appeal is only for when Apple's own text
  shows the app already complies, and it is Owner's call. Apple's appeal page asks for "specific reasons why you
  believe your app complies". A short review the same day with a proposed change to the check; a line in
  `claude-agents/reference/submission-log.md`.

## From the global rules file

Word for word, with cross-references updated, from "Standing rules" in Owner's global rules file as it stood before the studio review (lines 390-398 of
`claude-agents/history/CLAUDE.md.before-studio-review`; lines 395-403 of the live file on 21 Nov 2026, unchanged). The rules file now keeps it in one line, in its list of notes.

- **We follow Apple's review rules; we never ask Apple to bend them** (Owner, 19 Nov 2026: "apple's review process
  is rather rigid and we have to follow their rules and not asking them to adapt to our requests"). What we send
  already meets the App Review Guidelines as they read that day. The review notes explain what the reviewer needs to
  test, as Apple's checklist asks ("Include detailed explanations of non-obvious features and in-app purchases").
  They never ask for an exception, promise a later change, or ask Apple to tell us what it will accept. After a
  rejection we change the app or the listing. A reply gives only the facts Apple asked for. An appeal is only for
  when Apple's own text shows the app already complies, and it is Owner's call. Why: after Apple's first Easy
  Notes 1.1 rejection, the reply I drafted promised the price would change after approval and asked Apple to approve
  "on that basis"; Apple's next rejection cited 1.1.6 with an Extended Review warning. The details: the note
  `app-store-submission.md` (this note).
