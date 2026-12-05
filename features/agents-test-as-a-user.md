# Agents use the product as a user would

Definition: [Agents use the product as a user would](README.md#agents-use-the-product-as-a-user-would).

After a change, the builder uses the product the way a user would. An iPhone or iPad app runs in the Simulator on
Owner's Mac. A website runs as a copy on the Mac and is opened in the Claude app's built-in browser. The agent taps
and types, takes pictures of the screen, and tests every feature the change touches against its page, plus the
features the change could break. Before a release, every feature on the list is tried once and its "Last proved"
date is updated. Owner sees the pictures in the report and tests only what needs his hands.

**State: live since 12 Nov 2026 (Owner, 12 Nov 2026, allowed agents to tap and type in the Simulator and in a
local copy of his website). Not proved here:** no report has been checked for this map. Picture: not taken yet.

## Sub-features

- **iPhone and iPad.** Build, launch in the Simulator, tap, type, swipe, take pictures.
- **Websites.** A copy running on the Mac, opened in the built-in browser: read the page, click, fill forms with
  sample data, take pictures.
- **Tests for changed logic**, above all money and data. A bug fix first shows the bug, then shows it gone.
- **A failure is checked against its picture** before it is called a bug: the agent's own tap may have missed.
- **The limits.** Only in a Simulator or a local copy, only on sample data the test made itself, and only against a
  local or test backend. A build that talks to a live server or to live data is treated as the live site: no step
  that writes there, signs in or calls a paid service.
- **Never** on a real device, a live site, Owner's real data or his accounts. On a live site an agent only reads,
  plus a read-only request that Owner approved by exact host and path.
- **Mac apps** are driven by an agent only in a project where Owner has approved it.
- **Signed-in website pages** stay on Owner's list until that site has a test sign-in (a v6 idea).

## How a user gets to it

- It happens by itself at the prove step of every job that changes something a user sees.
- Owner sees the pictures, and a line per feature, in the report.

## How to try it

- **iPhone.** In an iPhone project's chat, ask for a small visible change. Look for Simulator pictures of each
  changed screen in the report, and a line for each feature tried, with its result.
- **Website.** In a website project's chat, ask for a small visible change. Look for pictures from the built-in
  browser with a local address (such as `localhost`) in them, never the live domain.
- **The limits.** Read the report: nothing written to a live address, no sign-in, nothing paid.

## Gotchas

- "It builds" is not proof and is never reported as tested.
- Some things need the real device or Owner's accounts (camera, real Touch ID, payment pages, the App Store).
  They go on his list with the reason.
- How well a second agent judges these pictures is not yet known (on the v6 list).
