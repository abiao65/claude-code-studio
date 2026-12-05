---
paths:
  - "**/*.swift"
  - "**/*.entitlements"
  - "**/project.yml"
  - "**/wrangler.toml"
  - "**/wrangler.jsonc"
  - "**/wrangler.json"
  - "**/worker.js"
  - "**/worker.ts"
  - "**/worker/**"
  - "**/src/index.js"
  - "**/src/index.ts"
  - "**/functions/**"
  - "**/features/**"
  - "**/*.xcconfig"
  - "**/project.pbxproj"
  - "**/api/**"
  - "**/server/**"
  - "**/*.py"
---

# App and server security — the full rules

Moved here word for word from the top rule "security is non-negotiable" in Owner's global rules file by the studio
review (November 2026). The rules file keeps them in short, under "Consumer apps with AI features" and "Keep model
PROMPTS server-side", and says to read this note before planning, building or reviewing any app or server code.
security-reviewer checks every product against them.

**Consumer apps with AI features**:
- API keys belong on a backend proxy (Cloudflare Worker pattern works well), not in the app binary
- Never BYOK (bring-your-own-key) for non-technical end users — they won't manage keys safely and support burden is high
- App Attestation (or equivalent platform attestation) enforced before public launch; log-only during dev is fine
- **App Attest must FAIL CLOSED** — reject requests with *missing/empty* attestation headers, not only those with
  *invalid* attestation. The app's shared `appSecret` ships in the binary and is extractable; if the backend waves
  through unattested requests, the secret alone lets anyone call your paid endpoints and burn your model spend. Verify
  with a probe: an unattested request to a charged endpoint must 401.
- **Keep model PROMPTS server-side** — have the Worker inject the system/extraction prompt; the client should send only
  raw content + a short mode label, never the full prompt. A prompt compiled into the client binary (or sent in the
  request body) is readable by anyone who decrypts the app or sniffs the network — it's your most copyable IP. Not a
  security hole (no key leaks), but the cheapest thing for a competitor to clone, so design it server-side from day one
  rather than retrofitting.
- Rate-limit every backend endpoint, validate request bodies, whitelist model/parameter values

**General hygiene**:
- TLS for everything; no plaintext HTTP API calls in production
- Don't log secrets, auth tokens, raw PII, or session cookies
- Platform-secure storage for tokens: Keychain on Apple, Credential Manager on Android, OS keystore on desktop
- Sanitize upstream errors before returning to clients (don't leak billing IDs, internal IPs, stack traces)

**When in doubt about a security trade-off**: explain the risk in one line, propose the safer pattern, and let the user
decide. Don't silently take the risky path. (This sentence also stays in the rules file.)

Related: the operational lessons (certificates, App Attest on Mac, session rotation, Worker secrets) are in the note
`apple-and-worker-operations.md`; account deletion is in `/Users/you/.claude/account-deletion-pattern.md`.
