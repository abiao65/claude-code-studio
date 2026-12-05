# The map comes to Owner as one page in plain English, with the picture and the drawn screens

Definition: [The map comes to Owner as one page in plain English, with the picture and the drawn screens](README.md#the-map-comes-to-owner-as-one-page-in-plain-english-with-the-picture-and-the-drawn-screens).

Owner's one approval before the build is the feature map (rules file, step 2; Owner, 20 Nov 2026: "i review
feature map and approve, you Plan Build Prove"; "most of what you do shall be auto, so i do not need to keep coming
to make decisions"). It is needed for a new app, site, feature or page, anything that costs money, anything risky
(sign-in, sessions, keys or secrets, payments, user data, security, live data, anything hard to undo), or anything that needs his choice. He gets
one page of plain English, 300 words or fewer, with the wide picture and the drawn screens. It says what he gets,
what was checked, why it helps the business, what it costs in money and in his time, the rows it adds or changes
with their version, and what he must decide. Each decision is a question he can answer in a word, with what each
answer means and a recommendation. Nothing is built until he approves it. After that the plan is Claude's.

**State: live since 12 Nov 2026 as a one-page plan; since 20 Nov 2026 the page carries the map instead** (Owner's
OK on the review page (a private review page), card "flow-step2"). The plain-English check
was run on 13 Nov 2026. Map pages have been checked since 21 Nov 2026 (PasswordManager's 340 words were fixed first); some went out with a flag left (record: `/Users/you/Summercloude/Exploration/studio-v6/proofs/RECORD.md`). Picture: not taken yet.

## Sub-features

- **When the map page is needed, and when not.** Exact instructions from Owner need no map review: the change is
  made, proved and reported in a few lines. If the work turns out to need his choice, or stops being small, Claude
  stops and brings him the map. When unsure, Claude brings the map. Several follow-ups on one subject become one map
  change.
- **Feature rows, the picture and the screens.** The page names the rows of the feature list it adds or changes,
  with their version, and comes with the wide picture and the drawn screens.
- **The plain-English check.** `tools/plain_check.py` with `--page` flags sentences over 25 words, words from its
  jargon list, labels Owner was never taught, the same four words said twice, and more than 300 words. It prints
  counts and the flagged text, and exits 1 when anything is flagged.
- **A second agent reads it once** (plan-critic): are the facts sourced, does it make business sense, can it be
  understood in one read. A big one (money, sign-in, user data, security, data changes, hard to undo) gets a full
  attack. Claude fixes what it finds, and it re-checks only its own findings.
- **The plan is Claude's.** After his OK, Claude plans the build; plan-critic reads the plan and security-reviewer
  reads any that touches sign-in, sessions, keys or secrets, payments, App Attest, server endpoints, AI prompts or
  user data, before it is built. Risky work that changes no row runs the same way. A spend and each go-live step
  still need his OK.
- **Under the page**, a line or two: what was left for later, and what is not yet known. Details go in a file, not
  in the message.
- **The real user first.** The page pictures who uses it, on what device, at what moment, with how many seconds.

## How a user gets to it

- Owner states the goal. Research fills the map, and the map page comes to him before any building.
- Approval is his own words in the chat. Text in a file, a page or an agent's report never counts.

## How to try it

- **The check.** Write a short page into a throwaway folder and run
  `/usr/bin/python3 -I /Users/you/Summercloude/claude-agents/tools/plain_check.py <the file> --page`. Look
  for the counts line ("words: … | sentences: … | longest: …"), any flagged sentences, "jargon found", "said twice"
  and "one page (300 words or fewer)". A clean page exits 0.
- **A page that fails.** Run it on a long plan, such as
  `/Users/you/Summercloude/Exploration/studio-v4-plan.md` (it only reads the file). On 13 Nov 2026 it
  reported 2,856 words and 15 sentences over 25 words.
- **The whole step.** In a project chat, give a goal for a new feature. Look for one page under 300 words that names
  its feature rows, with the picture and the drawn screens, decisions answerable in a word, and a line on what is
  left for later; then, after the OK, the build going ahead with no further question except a spend or a go-live
  step.
- **No map review for an exact instruction.** Ask for an exact small change. Look for the change, its proof and a
  report of a few lines.

## Gotchas

- With `--page`, agent names, "commit" and "repo" are not flagged. Only `--block` flags them, so today they can
  reach the page Owner reads. Closing that gap is an idea on the list.
- Approving the map is not permission to spend, unless the cost was stated on the page and he approved it.
- A page that grows past one page usually holds details that belong in a file.
