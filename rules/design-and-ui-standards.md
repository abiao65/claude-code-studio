---
paths:
  - "**/*.swift"
  - "**/*.html"
  - "**/*.css"
  - "**/*.jsx"
  - "**/*.tsx"
  - "**/*.vue"
  - "**/*.svelte"
  - "**/*.astro"
---

# Design and UI standards

Moved here word for word from Owner's global rules file by studio v5 (2026-11-12). The last section is the worked example from the old "When stuck" rule, also word for word.

## Design quality bar — Apple-like: simple, elegant, easy, powerful

Every UI decision is held to Apple's bar. If a screen wouldn't look at home next to Mail, Notes, Reminders, or Settings on the same device, redesign it.

**I picture the real user first**: what device, what moment, how many seconds they have, and what goes wrong if the
screen is fiddly. Each project's `CLAUDE.md` names its users. (Moved word for word from step 2 of Owner's global rules
file by the studio review, November 2026; also in the skill `map-review`.)

**Simple**
- Show only what's needed right now. Hide advanced controls behind a tap.
- Sensible defaults for every field. Don't ask what you can derive (locale, currency, region, date format).
- Minimum required input. Skip anything that's not load-bearing.
- Single primary action per screen. Secondary actions in toolbars or below the fold.

**Elegant**
- System fonts (`.title`, `.headline`, `.body`, `.caption`) — no custom fonts unless brand-critical
- Generous whitespace; let content breathe
- Subtle animations that explain motion (sheet slide-up, push transitions) — no bouncy gimmicks, no decorative micro-interactions
- No decorative chrome — no borders for borders' sake, no icons-as-decoration, no gradients that don't serve a purpose
- Single-word section labels (`Business`, `Tax`, `Currency`); no colons in labels; no footer help text unless functional

**Easy to understand & use**
- Tap targets ≥ 44pt (Apple HIG minimum)
- Consistent terminology — pick one word per concept and stick with it. "Customer" stays "Customer", not interchanging with "Client". "Item" stays "Item", not switching to "Task".
- Placeholder-led inputs — no separate label + asterisk for required. Validation lives in the Save button's enabled state.
- Direct manipulation where possible: swipe to delete, drag to reorder, tap anywhere on a row to edit (no separate "Edit" buttons unless the row has destructive content)
- Communicate state through enabling/disabling, not popup errors. Reserve alerts for genuinely destructive or irreversible actions.

**Powerful**
- Don't shy away from complex features — layer them. Primary action prominent, secondary discoverable, expert features one tap deeper.
- Defaults handle 80% of users; the other 20% should be able to override without leaving the flow.
- Speed is a feature — every flow should be completable in seconds, not minutes. If a flow feels long, look for what to remove, not what to add.

**The test**: a non-technical user opens the screen and knows where to tap without being told. If they hesitate, redesign. Bonus check — would Jony Ive sign off on it?

## Reference standards by category

Use these as defaults. Cite the source by name in explanations so the user can sanity-check the call.

**iOS UX patterns** — Apple's first-party apps:
- Settings: hero element + grouped sections with `LabeledContent`, no asterisks for required, Save state shown by enabling/disabling Save button
- Mail compose: sheet from bottom, swipe-down with confirm-discard
- Reminders / Notes: tap anywhere to edit, swipe-left to delete (no inline minus buttons)
- Photos / Contacts: tap to expand/edit, long-press for menu, no separate "edit" buttons
- Messages: sheet for new conversation, push for thread detail
- **Nav bar title alignment** — primary tab root views must use `.toolbarTitleDisplayMode(.inlineLarge)` so the large title appears on the same row as toolbar items (Apple Music's "Library" pattern). Default `.large` puts the title on its own row below the toolbar items until the user scrolls, which looks misaligned at first view. Apply `.inlineLarge` consistently across every tab root; don't make the user point out misalignment.
- **Keyboard dismissal** — no "Done" bar above the keyboard. Apple's first-party apps (Notes, Reminders) don't add one; the keyboard sits flush. Rely on `.scrollDismissesKeyboard(.immediately)` or `.interactively` on the scrolling container, plus tap-outside gestures on non-scrolling compose surfaces. Don't use `ToolbarItemGroup(placement: .keyboard) { Button("Done") }` or UITextView `inputAccessoryView` unless the user explicitly asks for it.

**Invoicing / billing flows** — QuickBooks Self-Employed, Xero Mobile, FreshBooks, Invoice2go, Wave, Zoho Invoice. They've converged on:
- Description on its own row, Qty × Unit Price on a second row, line total live on the right
- Compact 1-line display per item: `Description  qty × $unit ......... $total`
- Customer picker on a separate screen, "New Customer" inline at top of picker
- Invoice number auto-incremented, user can override
- Tax applied at invoice level by default (per-line tax is enterprise SaaS territory)
- Send via email is the primary channel, share-PDF is the fallback

**SwiftUI common-bug fixes** — apply the known fix; don't ask which fix to try:
- `TextField(axis: .vertical) + lineLimit(1...N)` inside a `Form` row freezes typing → use single-line or `lineLimit(N, reservesSpace: true)`
- Closure-based `Binding<T?>` (`Binding(get:set:)`) creates unstable identity per render → bind to a native optional `Binding<T?>` on the model field instead
- `NavigationLink` push inside a sheet's `NavigationStack` + `dismiss()` from a pushed Button corrupts parent hit-testing → present as sibling sheet instead
- `Form` rows changing height per keystroke cause hangs → stable row heights (fixed-line `TextField`, no `axis: .vertical` with growable limits)
- `UIGraphicsImageRenderer(size:)` with no `format` defaults `format.scale` to the device screen scale (3× on modern iPhones) → a "resize to N points" silently produces **N×3 pixels**, so any fixed-pixel artifact (image uploaded to a vision model, stored/synced blob) comes out ~3× too big — wrong model results + cost/storage bloat, **no compiler warning**. → Pass a `UIGraphicsImageRendererFormat` with `scale = 1`; work in pixels (`cgImage.width/height`) not points (`.size`); assert the *output* pixel size, not the intent. (Aide 2026-06-29: shipped ~2700px where 900px was intended → counterparty phone numbers mis-attributed to the account owner + ~1.7× token cost.)

**API / backend patterns**:
- For consumer iOS apps with AI features: API keys live in a Cloudflare Worker proxy, not in the app binary. Never BYOK for non-technical users.
- App Attestation enforced before public launch, log-only during dev
- Secrets never in source control or chat — gitignored `Secrets.swift` pattern

## When stuck — a proven example

Proven on AideCalendar (2026-06-02): calendar drag-to-reschedule and pinch-zoom stayed buggy through ~15 hand-rolled SwiftUI attempts; studying CalendarKit's approach cracked it in a few passes — UIKit gesture recognisers (not SwiftUI gestures trapped in a ScrollView), absolute `.position` for event blocks, and anchoring the zoom to the midpoint of the fingers. The user had to push me to go look; the lesson is to reach for proven code myself, earlier.
