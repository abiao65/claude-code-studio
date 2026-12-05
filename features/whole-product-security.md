# A security check of the whole product before each release, and monthly for live ones

Definition: [A security check of the whole product before each release, and monthly for live ones](README.md#a-security-check-of-the-whole-product-before-each-release-and-monthly-for-live-ones).

Before each release, and each month for a live product, security-reviewer checks the whole product, not only the
change. It checks it against the product's Protect rows, the studio's Protect checklist and the security rules in
Owner's rules file: no secret in what ships, servers that fail closed, prompts kept on the server, and a limit per
user on every paid endpoint.

**State: live since 20 Nov 2026, not proved.** v6 switched on in every project that day (Owner: "All projects"): the rules that schedule it (steps 6 and 7), security-reviewer's whole-product brief
and the checklist. Picture: none; it is an agent's report.

## Sub-features

- **Gaps against the checklist**: every applicable threat that no Protect row covers and no reason rules out.
- **The rules-file checks** above, across the whole product.
- **Probes stay local** unless the brief names a host.

## How a user gets to it

- Before each release of any product, and each month for each live product, from the main chat.

## How to try it

- **A planted gap** is the test on [the Protect area page](journeys-and-protect.md).
- **Before any product's next release**, brief security-reviewer for a whole-product check with its map, its
  Protect rows and not-applicable line, and the checklist. Look for: gaps named by checklist threat, the four
  rules-file checks each answered with evidence, and no probe sent to a host the brief did not name.

## Gotchas

- A server that switches a safety check off when its setting is missing fails open: a whole-product check reports
  it, and each such server gets its own fix plan.
