# Maps follow each user's journey, plus a Protect area that covers the studio's 10-area Protect checklist

Definition: [Maps follow each user's journey, plus a Protect area that covers the studio's 10-area Protect checklist](README.md#maps-follow-each-users-journey-plus-a-protect-area-that-covers-the-studios-10-area-protect-checklist).

Each product's map follows each kind of user through their journey (a buyer and a seller each get their own areas).
Its last area is Protect: the measures that stop attacks, fraud and abuse, one row per measure, each naming the
threats it stops. Every threat on the studio's Protect checklist that applies to the product is covered by a row, or
ruled out in one line under the table, `Protect, not applicable:`, with the reason. Owner approved the ten areas on
19 Nov 2026, all "Cover" (review page (a private review page)).

**State: live since 20 Nov 2026, not proved.** v6 switched on in every project that day (Owner: "All projects"): the map note's journeys and Protect area, the checklist at
`reference/protect-checklist.md` and security-reviewer's whole-product brief. Picture: none yet.

## Sub-features

- **One journey per kind of user**: the area names the user ("Seller: list an item").
- **Protect rows**: each is a measure ("A spend limit per account on our AI server") and says which threats it stops.
- **`Protect, not applicable:`** one line under the table, each threat with its reason ("SMS pumping: no SMS sign-in").
- **Gaps**: a threat neither covered nor ruled out; security-reviewer reports it.

## How a user gets to it

- Owner sees Protect as the last column of the wide picture (`<Product> Map.pdf`).
- security-reviewer reads the Protect rows and the checklist in its whole-product check (see
  [the whole-product check](whole-product-security.md)).

## How to try it

- **The shape draws.** In a throwaway copy of `reference/feature-map-sample/features/`, add two journeys and a Protect
  area with three rows and a `Protect, not applicable:` line, then run
  `/usr/bin/python3 -I /Users/you/Summercloude/claude-agents/tools/feature_map_view.py <that README.md>`.
  Look for: each journey and Protect as their own columns in `<Product> Map.png`.
- **A gap is found.** Leave one applicable threat out of both the rows and the not-applicable line, and brief
  security-reviewer for a whole-product check of that copy. Look for: exactly that threat reported as a gap, and none
  of the ruled-out ones.

## Gotchas

- A reason that stops being true (SMS sign-in is added) makes the threat apply again.
- The checklist's likely and cost ratings are the researcher's judgement, not a measurement; Owner kept them as such
  on 20 Nov 2026. They set the order of work, not whether a threat is covered.
