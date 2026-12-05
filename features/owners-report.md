# One short report by feature, with the picture

Definition: [One short report by feature, with the picture](README.md#one-short-report-by-feature-with-the-picture).

At the end of a job Owner gets one short report, set out by feature, with the new wide picture of the feature map.
It says what was built and the proof for it. Then comes a numbered list of only what needs his hands (a real device,
his accounts, a real sign-in, a payment page, the App Store) or his judgement (how it looks and feels, wording, a
business choice). Each item says why it needs him, and anything not proved is on the list too. He replies "passed"
or lists problems. A check he postpones is kept in the project's `TEST-LEDGER.md`.

**State: live since 12 Nov 2026.** 14 projects had a `TEST-LEDGER.md` on 13 Nov 2026; only EasyKeyboard's uses
the four v5 headings so far. No report has been checked for this map yet. Picture: not taken yet.

## Sub-features

- **By feature, with the picture.** One part per feature touched, and `<Product> Map.pdf`.
- **Owner's list.** Numbered. Each item says why it needs him. "Not proved: …" is said plainly and is on the list.
- **After his reply.** Claude fixes the problems and proves the fix. He re-tests only his own items.
- **The ledger.** `TEST-LEDGER.md` has four headings: needs Owner, agent checks, watch for, done. Its open items
  are raised at the start of the next session and before any release.
- **Approved work is shown** as his approval quoted with its date, what is being done now, and a short checklist,
  once at the start and once at the end.
- **How it is written.** Short, the answer first, each thing said once. Anything he will copy comes whole, in its
  own box.

## How a user gets to it

- At the end of every job, in the chat.

## How to try it

- **A report.** Read the end of any finished job's chat. Look for parts by feature, the picture, and a numbered list
  where each item says why it needs Owner.
- **The ledgers.** `find /Users/you/Summercloude -maxdepth 4 -name TEST-LEDGER.md -not -path '*/node_modules/*'`
  lists them (14 on 13 Nov 2026). Open `/Users/you/Summercloude/EasyKeyboard/TEST-LEDGER.md` and look for
  the four headings: needs Owner, agent checks, watch for, done (numbered 1 to 4 there).
- **Open items raised.** Start a new chat in a project whose ledger has open items, and ask for something. Look for
  the open items in the reply.

## Gotchas

- A new chat's first line is its name, and Claude answers only "Ready." So the open items in the ledger come with
  the reply to the first real request, not before it.
- Ledgers written before v5 still use older headings. Each moves to the four headings at its project's next
  planned job.
- A report that is long or repeats itself breaks the rule it serves. The v6 measurement counts long messages.
