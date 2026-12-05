# Drawn screens of the app or site, made from the feature map

Definition: [Drawn screens of the app or site, made from the feature map](README.md#drawn-screens-of-the-app-or-site-made-from-the-feature-map).

New screens and changed flows are drawn before they are built. One chat draws them from the map in the
app's own code, with sample data (SwiftUI for Apple apps, the site's own code for a site), runs them, and saves a
picture of each in `features/screens/`, named after its row. They come to Owner with the map, in the same review; until he approves, only the parts with
no screens are built. If he changes a row, its screens are drawn again. When a screen changes after his approval, the new picture goes to him before it is built. The
approved code becomes the real screen. An exact instruction from Owner needs no drawing (rules file, the feature
map; the note `feature-map.md`, "Drawn screens").

**State: live since 20 Nov 2026, not proved.** v6 switched on in every project that day (Owner: "All projects").
Dual Camera, Easy Notes and WikiGames have drawn screens since 20 Nov 2026; on 24 Nov a WikiGames page came without them (record: `/Users/you/Summercloude/Exploration/studio-v6/proofs/RECORD.md`). Picture: none yet.

## Sub-features

- **Drawn in the app's own code**, with sample data, and run.
- **A picture per screen** in `features/screens/`, linked from its feature page.
- **Owner's approval** before that part is built; a changed screen goes back to him.

## How a user gets to it

- With the map page for a new screen or a changed flow, in the same review (Owner's OK, 20 Nov 2026, card
  "flow-screens").

## How to try it

- **At the next job that adds a screen**, look for: a picture in `features/screens/` named after its row and linked
  from its page, showing only sample data; Owner's approval in the chat before that part is built; the built screen
  matching the approved picture, which the second agent checks (rules file, step 4: "list, pages, screens and
  pictures match the product").

## Gotchas

- A picture shows only sample data: no key, token or password, no real customer's data and none of Owner's details
  (`feature-map.md`, Safety).
