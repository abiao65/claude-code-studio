---
paths:
  - "**/*.swift"
  - "**/*.xcconfig"
  - "**/*.entitlements"
  - "**/project.yml"
  - "**/project.pbxproj"
  - "**/wrangler.toml"
  - "**/wrangler.jsonc"
  - "**/wrangler.json"
  - "**/worker.js"
  - "**/worker.ts"
  - "**/worker/**"
  - "**/src/index.js"
  - "**/src/index.ts"
---

# Apple and Cloudflare Worker operations — lessons from incidents

Moved here word for word from Owner's global rules file by studio v5 (2026-11-12), except the section "iOS unit tests", which is new wording. The hard rule on bundle IDs and free Apple teams stays in the global file in short; the studio review (November 2026) moved its full text here word for word, in the last section. The security rules for apps with AI features are in the note `app-security.md`.

## Secrets, certs, attestation — operational gotchas (transferable across apps)

Production lessons from incidents. Pair with the rules above. These transfer to any iOS app + Cloudflare Worker stack, and most carry over to Android / web.

### Copy secrets byte-clean — never via a GUI editor

Don't `Cmd-A Cmd-C` a `.pem` / `.p8` / token file from TextEdit, Notes, Sublime, etc. GUI editors silently insert BOM, smart quotes, or normalised whitespace. The visible text looks right; the underlying bytes don't, and the value corrupts on the way through.

Byte-clean methods:
- `pbcopy < /full/path/to/file.p8` — shell redirection, raw bytes into clipboard.
- Or skip the clipboard entirely: `wrangler secret put KEY < /full/path/to/file.p8` (or any tool that reads stdin).

### macOS `security find-generic-password -w` hex-encodes multi-line values

This is documented but easy to miss. When the stored Keychain value contains newlines or non-printable bytes, `-w` returns it as a lowercase hex string. Single-line values pass through as-is. Any restore script that pipes `-w` output to a downstream consumer must detect hex for known multi-line secrets (`^[0-9a-fA-F]+$` + even length) and `xxd -r -p` decode before passing it on.

Multi-line affected secrets: any PEM (APNs auth keys, App Store Connect API keys, RSA/EC private keys). Single-line API tokens unaffected.

### Diagnostic logging for crypto/format errors — shape only, never the value

When a key/secret fails to parse, log diagnostics constrained to the **shape** of the input and the **public** structure of the decoded blob. Never log actual bytes.

Safe shape diagnostics:
- input length, decoded length
- "has PEM BEGIN: true/false", "has PEM END: true/false"
- count of non-base64 chars in the inner portion
- first 4-8 bytes of decoded DER as hex — these are the public ASN.1 header (SEQUENCE tag, length bytes, algorithm OID), not secret material

A valid Apple `.p8` EC-P256 PKCS#8 key starts with `30 81 87 30 13 06 07 2a` — recognisable head.

### Lenient PEM parsing

Accept multiple `BEGIN`/`END` header variants — Apple sometimes ships keys as `BEGIN PRIVATE KEY` (PKCS#8), other tools as `BEGIN EC PRIVATE KEY` (SEC1). A regex that hard-codes only one of the two headers is the silent-failure mode.

### App Attest on Mac — not supported at all (Catalyst included)

App Attest is not available on any Mac. Apple's `DCAppAttestService.isSupported` documentation (read 2026-10-05): on an app running on a Mac the value is `false`, and "This includes Mac Catalyst apps, and iOS or iPadOS apps running on Apple silicon." (Corrected 2026-10-05 — an earlier version of this section said Mac Catalyst builds work; Apple's page says they don't.) If an app runs on Mac in any form AND the backend enforces App Attest, Mac users are locked out of charged endpoints.

Choices when this matters:
1. Set `SUPPORTS_MAC_DESIGNED_FOR_IPHONE_IPAD=NO` (and ship no Catalyst build) so the app is not offered on Mac.
2. Or design a separate Mac path for the backend with its own protections — a deliberate security decision, planned and reviewed like any other.

Diagnostic signal: server returns "missing attestation headers" 401 AND the client never POSTs to `/attest` between failed requests → the client found App Attest unsupported (any Mac form, or the Simulator).

### Bundle ID renames cascade

A bundle ID change is a hard cascade. After the rename:
- App Attest keys invalidated — devices must re-attest.
- APNs device tokens become invalid — pushes return `400 DeviceTokenNotForTopic`. Server should auto-delete on this status (same as `410 Unregistered` and `400 BadDeviceToken`).
- Keychain entries scoped to old bundle ID are inaccessible from the new app — users may appear "signed out".
- App Store-distributed apps: old install + new install are different apps; users must install the new one.

Plan a deprecation window before renaming production apps.

### Session token rotation invalidates every active session

HMAC-signed session tokens are bound to the signing key. Rotate it → every existing token fails with "bad signature". Client should distinguish 401-bad-session from 401-bad-attestation (parse body, look for "session" / "attest" hints) and route session failures to a sign-out flow — NOT to the attestation re-issue path. Otherwise users loop "retry attest, still 401" until they manually sign out and back in.

### APNs silent push dead-token cleanup

Three responses mean a dead token; delete from your `user_devices` (or equivalent) table on each (Apple, "Handling notification responses from APNs"; corrected 2026-10-05 — an earlier version said "410 BadDeviceToken", which Apple never sends):
- `410 Unregistered` — the token is no longer active for the topic (app deleted, notifications revoked).
- `400 BadDeviceToken` — the token is invalid (e.g. a sandbox token sent to production, or malformed).
- `400 DeviceTokenNotForTopic` — token was issued for a different bundle ID (almost always a bundle-ID rename leftover).

Without cleanup, you waste APNs calls and log space forever.

### Real-time cross-device sync — push, not poll

For features involving cross-device state (subscription counters, records, preferences), default to silent push (iOS APNs `apns-push-type: background, content-available: 1`; Android FCM `priority: high, data-only`), not polling. Polling at 60s feels stale; push delivers in 1-2s. Wire the silent-push handler to refresh everything cheap — handlers can ignore the payload type and just call sync + entitlement-refresh in parallel.

Debounces (e.g. 3s coalesce in your sync service) are fine for typing-bound bindings, but explicit-commit paths (Save button, swipe-delete, AI commit) must skip the debounce and push immediately.

### Per-app Worker + secret hygiene

Cloudflare Worker secrets are global per-Worker — no per-route scoping. Serving multiple apps from one Worker forces awkward namespacing (`APP_A_OPENAI_KEY`, etc.). Cleaner: one Worker per app, each with its own clean secret set.

Worker renames create a new Worker (Cloudflare can't rename in place). KV/D1/R2/rate-limiter bindings auto-migrate via wrangler.toml; **secrets do not** — re-run the restore script on the new Worker. There's also a `wrangler secret put` quirk where it errors with "latest version isn't currently deployed" — fix: `wrangler deploy` first, then `wrangler secret put`.

## iOS unit tests

Add or extend unit tests for the logic just changed, especially money and data correctness, and run them before anything is called proved (step 4 of the global rules file). Each iPhone project has its own test target and names it in its `CLAUDE.md`. Example, Invoice Kangaroo's hostless target: `xcodebuild test -scheme InvoiceKangarooTests -destination 'platform=iOS Simulator,name=<sim>'`.

## Hard rule — NEVER let a bundle ID register under a free/personal Apple team (full text)

Word for word from Owner's global rules file as it stood before the studio review (lines 264-273 of
`claude-agents/history/CLAUDE.md.before-studio-review`). The rules file keeps the rule in short; this is its full text,
with the traps and the history. I read it before the first signed build of any app and before any bundle ID choice.

For ANY real app, code signing must use the intended **paid organization** team (e.g. SUMMERCLOUDE PTE. LTD., Team ID `TEAMID0000`) — never a free/personal team.

- Xcode "Automatically manage signing" + free provisioning **silently registers the bundle ID under whichever Apple ID / team is active** the first time it signs. If that's a *free/personal* account (e.g. an `admin@…` Apple ID with no paid membership), the bundle ID is consumed **globally** and **cannot be deleted** — free teams have no Identifiers section in the developer portal. The bundle ID is then unrecoverable for the org account (short of expiry or Apple Support).
- **Before the first signed build:** set `DEVELOPMENT_TEAM` to the org Team ID in the project (project.yml / build settings) AND confirm Xcode's active account/team matches. Prefer registering the explicit App ID in the portal under the org team *first*.
- Watch the trap: an "Apple Development" cert is named after the *individual* (e.g. "Apple Development: YOUR NAME"), not the org — the team is the cert's OU. Don't judge the team by the cert's name; judge by the Team ID.
- If a bundle ID shows **"not available"** to register under the org team, it's almost certainly already grabbed by a personal team. Don't fight it — use a slightly different bundle ID (append `.app`, matching SUMMERCLOUDE's convention e.g. `com.summercloude.invoicekangaroo.app`). Bundle IDs are invisible to users.

(Owner made this a hard rule 2026-07-09 after `com.summercloude.dualcamera` got eaten by `owner@example.com`'s free personal team via Xcode free provisioning and couldn't be deleted; DualCamera now ships as `com.summercloude.dualcamera.app` under SUMMERCLOUDE.)
