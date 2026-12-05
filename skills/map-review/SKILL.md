---
name: map-review
description: Step 2 of Owner's studio process. Use when bringing a feature map, or a change to one, to Owner for his approval before a build - the one-page review in plain English, its checks (plain_check and plan-critic), the wide picture and the drawn screens.
---

# Step 2: the map review page

Moved word for word from step 2 and the feature-map section of Owner's global rules file by the studio review
(November 2026; lines 30-34, 43-45, 92-96, 103-110 and 117-118 of `claude-agents/history/CLAUDE.md.before-studio-review`).
The rules file keeps when the map needs his approval, that exact instructions need none, that only his words count,
and that the plan is mine. The map's shape is in the note `feature-map.md`.

- **Owner's one approval before the build is the feature map** (Owner, 20 Nov 2026: "i review feature map and
  approve, you Plan Build Prove"; "most of what you do shall be auto, so i do not need to keep coming to make
  decisions"). It is needed when the job is new (an app, a site, a feature, a page), costs money, is risky (sign-in,
  user data, security, payments, live data, anything hard to undo), or needs a choice that is his (price, scope, what
  users see). Several follow-ups on one subject become one map change, built in one pass.
- **I picture the real user first**: what device, what moment, how many seconds they have, and what goes wrong if
  the screen is fiddly. Each project's `CLAUDE.md` names its users.
- **Drawn screens.** New screens and changed flows are drawn before they are built: one chat draws them from the
  map in the app's own code, with sample data: SwiftUI for Apple apps, the site's own code for a site.
  Pictures of them are saved beside the map and come to Owner with it, in the same review; until he approves, only
  the parts with no screens are built. If he changes a row, its screens are drawn again. An exact instruction from
  Owner needs no drawing.
- **The pictures are drawn from the list** after every change, a wide one and one for a phone, by
  `/usr/bin/python3 -I /Users/you/Summercloude/claude-agents/tools/feature_map_view.py <the project's features/README.md>`.
  The wide one goes with every map he approves and every report.
- **The map comes to him as one page of plain English**, 300 words or fewer (Owner kept this number on 20 Nov 2026:
  research found no standard): what he gets, what I checked, why it helps the business, what it costs in money and in
  his time, the rows it adds or changes with their version, and his decisions, each answerable in a word, with what
  yes and no mean and my recommendation. With it come the wide picture and the drawn screens. Under the page: what is
  left out and what is not yet known. Details go in a file.
- **Before he sees it**, the page passes
  `/usr/bin/python3 -I /Users/you/Summercloude/claude-agents/tools/plain_check.py <file> --page`, and
  plan-critic reads it (a full attack on a big one). I fix what it finds, and it re-checks only its own findings.

Every number and recommendation on the page follows the hard rule "nothing reaches Owner unverified". A tap on a
review page never approves a go-live step (rules file, step 6).
