---
paths:
  - "**/*.swift"
  - "**/project.yml"
  - "**/features/**"
  - "**/feature-maps/**"
  - "**/Store/**"
  - "**/fastlane/**"
---

# The rating prompt — every app, from version 1

Moved here word for word from "Standing rules" in Owner's global rules file by the studio review (November 2026). The
rules file keeps one line in its list of notes: every app asks for a rating from version 1. I read this note before
planning version 1 of any app and before building or changing its rating prompt.

- **Every app asks for a rating from version 1, and asks actively** (Owner, 19 Nov 2026: "Apps must build in rating
  prompt in version 1", "we have to be proactively asking for rating"). Ratings drive App Store ranking (Knowledge
  `marketing/APPSTORE-ASO.md` §7), and the app's feature list carries the prompt as a row in version 1.0. It uses
  Apple's own prompt, the only kind Apple allows (guideline 5.6.1), at the first good moment: "at the end of a
  sequence of events that they successfully complete" (Apple's "Requesting App Store reviews", read 19 Nov 2026). It
  asks again in each new version, up to Apple's limit: "a maximum of three times within a 365-day period" (same page),
  so a chance is marked used only once the request has actually gone to Apple (Knowledge `marketing/APPSTORE-ASO.md`
  §5). **Much sooner** (Owner, 30 Nov 2026: "Yes. Ask much sooner.", after Mouse Aide's wait of 7 days installed and
  3 days of use left it with 1 rating): it asks right after the first time the app does its job for the person, with
  no waiting days, use counts or session counts of our own; Apple sets none. It never asks at launch ("Avoid showing a request for a review immediately when a user launches your app"),
  during onboarding or in the middle of a task. A "Rate <app>" item in the menu opens the App Store's write-a-review
  page at any time, with the `action=write-review` link Apple's own sample uses. Apple never shows the prompt in
  TestFlight, so it is proved in a Debug build, where it always shows (Apple's requestReview documentation). Nothing is
  ever locked behind a rating (3.2.2(x)).
