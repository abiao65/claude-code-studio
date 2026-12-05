# Every app asks for a rating from version 1, with Apple's own prompt

Definition: [Every app asks for a rating from version 1, with Apple's own prompt](README.md#every-app-asks-for-a-rating-from-version-1-with-apples-own-prompt).

Every app asks for a rating from version 1, and asks actively. It uses Apple's own prompt, the only kind Apple allows
(guideline 5.6.1), at the first good moment: "at the end of a sequence of events that they successfully complete"
(Apple's "Requesting App Store reviews", read 19 Nov 2026). It asks again in each new version, up to Apple's limit of
"a maximum of three times within a 365-day period" (same page). It never asks at launch, during onboarding or in the
middle of a task. A "Rate <app>" item in the menu opens the App Store's write-a-review page at any time. Owner,
19 Nov 2026: "Apps must build in rating prompt in version 1", "we have to be proactively asking for rating".

**State: live since 20 Nov 2026, not proved.** v6 switched on in every project that day (Owner: "All projects").
No app has been checked against it since; on 19 Nov, Easy Keyboard had no prompt (`/Users/you/Summercloude/Exploration/studio-v6/DETAILS.md`, §0).
Picture: none yet.

## Sub-features

- **Apple's prompt** at the end of a successful sequence, once per version, at most three times in 365 days.
- **A chance is marked used** only once the request has actually gone to Apple.
- **"Rate <app>" in the menu**, with the `action=write-review` link Apple's own sample uses.
- **A row in version 1.0** of each app's feature list.

## How a user gets to it

- The prompt appears after a task the user completes; the menu item is there at any time.

## How to try it

- **In a Debug build in the Simulator**, complete the app's first successful sequence. Look for: Apple's prompt.
  Then quit and relaunch: no prompt at launch or during onboarding.
- **The menu item**: tap "Rate <app>". Look for: the App Store's write-a-review page opening.
- **The limit**: a unit test shows a chance is marked used only after the request goes to Apple, and no more than
  three in 365 days.

## Gotchas

- Apple never shows the prompt in TestFlight, so it is proved in a Debug build, where it always shows (the rules
  file, citing Apple's requestReview documentation).
- Nothing is ever locked behind a rating (guideline 3.2.2(x)).
