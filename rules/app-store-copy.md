---
paths:
  - "**/Store/**"
  - "**/fastlane/**"
  - "**/metadata.md"
  - "**/*AppStore*"
  - "**/*appstore*"
---

# App Store copy — the full rules

Moved here word for word from Owner's global rules file by studio v5 (2026-11-12). Until the studio review (November
2026) the two rules stayed in short in the global file, under "Standing rules": "**App Store wording.** Say what the
app gives, never a limitation, a competitor's weakness or the reader's frustration. Name and subtitle exist to be found,
not to describe." The rules file now names this note in its list of notes, for any App Store text.

## App Store copy — positive framing always, and name/subtitle are search fields

Applies to every app. Two rules that are easy to violate by instinct.

**1. Positive framing, everywhere.** Name, subtitle, promotional text,
description, release notes, screenshots. Say what the app gives; never sell by
naming a limitation, a competitor's shortcoming, or the reader's frustration.

- Lead with the promise, not the setup. A draft opening "macOS gives you one
  scroll setting" spent the largest type on the card describing Apple's product.
- State facts about the binary instead of refusals: "works entirely offline"
  beats "no network, no subscription"; "contains no network code at all" beats
  "no account, no analytics, no network".
- Never frame the reader as frustrated — "…the other, finally" was cut for this.
- Never disparage your own previous version in release notes. The people reading
  them bought it.
- It does **not** reach words doing grammatical work. "Invert direction, not
  trackpad" defines which device is affected; it names no limitation, no
  competitor and no frustration, so it does not violate this rule. Swapping
  "not" for "keep" there produced a phrase that does not parse — a worse
  subtitle in the name of a rule it never broke. Apply the rule to claims, not
  to conjunctions.
- It is also usually more accurate. Natural scrolling is a deliberate Apple
  design choice, not a defect, and artwork Apple reviews is a poor place to tell
  people their Mac is wrong.

**2. Name and subtitle exist to be found, not to describe.** They are the two
highest-weighted indexed fields. Positioning belongs in the promotional text,
description and screenshots.

- Test every term by writing the search phrase it lives in. If you cannot, cut
  it. This removes words that merely sound relevant — "device", "wireless",
  "mice", "bluetooth" are hardware searches, not problem searches.
- Never repeat a word across name, subtitle and keywords. Apple indexes the
  three separately, so a duplicate is paid for twice and bought once.
- Unused space is fine. 81 of 100 keyword characters, all earning, beats 99 with
  padding. A keyword nobody types costs relevance; an empty character costs
  nothing.
- Keep a `Store/metadata.md` in the repo recording what is **live**, with
  anything proposed marked as a proposal, and verify against App Store Connect
  before writing it down. On Mouse Scroll this file recorded a *recommended*
  subtitle as though it were live, and every keyword analysis built on it was
  wrong for days — the exact drift the file existed to prevent. A recommendation
  already adopted must never be re-proposed.

(Owner made both rules standing across all apps on 13 September 2026, after the
same instinct had to be corrected in four fields of one listing.)
