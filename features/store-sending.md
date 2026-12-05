# After Owner's yes, a fixed tool sends a checked submission to App Store Connect; release, price and withdraw follow

Definition: [After Owner's yes, a fixed tool sends a checked submission to App Store Connect; release, price and withdraw follow](README.md#after-owners-yes-a-fixed-tool-sends-a-checked-submission-to-app-store-connect-release-price-and-withdraw-follow).

One command in Terminal fills in a version in App Store Connect: every language's texts, the review notes, the
screenshots and "Manually release this version". It reads it all back and stops. Owner then chooses the build and
clicks Submit for Review in App Store Connect himself; the tool never does either. It sends only what the submission
check and the App Review check passed. It shows every change against what Apple holds now, and writes nothing, a new
version included, until Owner types the version. Release, price and withdraw follow in a second pass, once `submit`
has worked on Dual Camera 1.6.

**Changed 29 Nov 2026** (Owner: "ok" to the plan,
`/Users/you/Summercloude/Exploration/studio-v7/store-sending/PLAN-individual-key.md`, with its security
review's nine fixes):
- It signs in with an **individual key** of a second App Store Connect user (Developer + Marketing, no certificates
  access), as Apple's "Generating tokens for API requests" describes: `sub` is "user" and there is no `iss`. A team key
  is refused, even one already stored.
- It **never chooses the build and never submits**. `submit` runs only with `--stop-before-review`; without it, it
  stops before reading the key. The confirm screen and the last line say: "Then in App Store Connect: choose build
  <version (build)> and click Submit for Review."
- **A write list.** Every request must match one entry by exact method and path, with no query on a write, a body of
  the entry's exact shape and only ids this run read for the record's app (or made). Anything else, a build named in
  any body included, stops before it leaves the tool (`Sources/WriteList.swift`).
- **`setup` fails closed.** It checks the key from memory before storing it: the app must answer 200 and
  certificates, bundle IDs and profiles must each answer 403. Anything else, or an interruption during the checks,
  stores nothing, exits with an error and tells Owner to revoke the key. The download folder must hold one
  `.p8` file whose name contains the Key ID typed (10 or 12 capitals and digits; an individual key's ID had 12 on
  5 Dec 2026). The download folder and everything in it, a browser's `.download`
  bundle or any subfolder included, is deleted on every way out: Control-C, a closed window and a kill (TERM) are
  all handled the same way.

Owner approved both decisions on 21 Nov 2026 ("both yes"): build it, with one App Store Connect key and the rules
text in DETAILS §10, reversing his 18 Nov "No App Store Connect key"; and use a team key, unless setup shows it can
reach signing certificates. The plan, Apple's pages quoted (read 21 Nov 2026), the key handling and both reviews:
`/Users/you/Summercloude/Exploration/studio-v6/store-sending/DETAILS.md` (v2.5). This page says what done
means; where it and DETAILS differ, the page is fixed before the build goes on.

**State: put off to a later version, until Owner calls for it** (25 Nov 2026: "ok, revoke, we will move to a later version till i call for it,"). Pass 1 is built, judged and merged to `main`, and
was installed that day from commit e8f7360. `setup` stored a team key (App Manager) and its two read-only calls gave 200 for Dual Camera
and 200 for certificates, so his 21 Nov condition applies. [Apple's roles table](https://developer.apple.com/help/account/access/roles/)
lets an App Manager with certificate access "Create and revoke distribution certificates". Before it comes back: support for an
individual key of a second App Store Connect user (Apple: no `iss`, `sub` is "user"; it isn't stated whether such a key can submit), a
mistyped Key ID caught before the file is lost (met on 29 Nov by the file-name check: the one `.p8` file must name the
Key ID typed), a security review and a new install. Until then submissions go by hand, as on 24 Nov. Picture: none yet; it is a
Terminal tool, and its confirm screen gets a screenshot, on sample data, once built. **29 Nov 2026:** the
individual-key change above is built and tested against the stand-in on branch `store-send-individual-key`, judged
(PASS) and security-reviewed (its medium and three low findings fixed the same day); not yet merged or installed.

## Sub-features

- **The send set.** The installed check, in a new strict mode, prints the one set of data the tool may send. The tool
  never parses the record itself; it hands the check the record's bytes. Strict mode refuses any override, any control
  character, terminal escape or direction mark, and an App Review row that doesn't match the texts now. Its SHA-256 is
  the send code (DETAILS §3).
- **The ten gates, in order** (DETAILS §3): a real terminal; the installed, hardened tool; the installed check equal to
  the repository's; the strict check on the record's exact bytes; the keychain locked, then unlocked at Apple's prompt;
  Apple's live state read and the check run again with it; the right version state, never the live app information;
  every purchase approved; Owner's approval line with the send code; his typed version after seeing every change.
- **Only the studio's apps.** A reviewed list of the studio's App IDs is written into the tool's root-owned manifest at
  install. Any other App ID is refused, and the app check compares Apple's `id` exactly, never a name (DETAILS §16).
- **`setup`.** Once: opens the tool's own keychain first (refusing one that already holds a key), then makes a fresh
  0700 folder in `/private/tmp` for the downloaded key; asks only for the Key
  ID; takes only one `.p8` file whose name contains that Key ID; reads it and deletes it; then, with the key in memory only, makes
  four read-only calls, the record's app and `GET /v1/certificates`, `/v1/bundleIds` and `/v1/profiles`
  (`?limit=1`), printing only the status codes. Only on 200 for the app and 403 for each of the other three does it
  store the key; anything else stores nothing and tells Owner to revoke it. The download folder is deleted on every
  way out.
- **The key.** An individual key, made by the second App Store Connect user (Developer + Marketing, All Apps, no
  Certificates, Identifiers & Profiles), kept only in the tool's own keychain, readable only by the tool. It is stored
  under two names in turn, so a reinstall cut short still leaves a readable key; more than one item that trusts the
  tool is refused (DETAILS §4.3); an item holding an issuer (a team key) is refused.
- **The write list** (`Sources/WriteList.swift`). The only writes: make the version (Manually release) or set its
  release option to Manually; the version's and the app information's texts; review notes; library images, their
  placements and their order. Every other write is refused before it is sent, among them choosing the build, review
  submissions, purchases, prices and availability.
- **The tool.** Installed only by Owner with his Mac password, from the reviewed commit, built and signed as root so
  nothing in his account can change or inject into it (DETAILS §5).
- **Read-back and run file.** After writing, it reads everything back, stops before submitting on any difference,
  writes `sent-<date>-<time>-<command>.md` beside the record, and runs the full check again. Nothing printed or written
  holds the key, the key ID, the issuer ID, a sign-in token or an upload address.
- **`look`.** Sends nothing: shows what App Store Connect holds against the record. `look --all-apps` is the sweep after
  a possible leak: counts and states on every app, never an email address (DETAILS §4.4).
- **The rules text.** DETAILS §10 applied, each old text replaced, not stacked: the studio's step 6, part F and the new
  part G of `reference/submission-process.md`, the record's Sending table, the App Review checker's line, and
  `store-send` on the studio guard's always-ask list. The proof dates of this list's rows "Owner approves each push,
  deploy, spend and submission" and "Pushes, deploys, uploads … wait for Owner's OK at a prompt" were cleared on
  21 Nov 2026 (the map Owner approved) and stay cleared until each is proved again with `store-send`.
- **Pass 2:** `release`, `price`, `withdraw`, built and proved the same way.

## How a user gets to it

- Owner's report before a submission (`reference/submission-process.md`, part F) ends with the send code. He says
  yes in the chat; the chat writes his words, the date and the code in the record's Sending table.
- He then pastes the one command the report gives into Terminal himself:
  `/usr/bin/env -u FPATH -u OSLogRateLimit /usr/local/libexec/summercloude/store-send submit --record <the record's full path> --stop-before-review`. He types the keychain
  passphrase, reads every change, compares the code, and types the version. Then, in App Store Connect, he chooses the
  build the last line names and clicks Submit for Review.
- A chat that tries to start `store-send` waits at the studio guard's prompt (`tools/studio_guard.py`).

## How to try it

**Agents:** only against the local stand-in of Apple's API, made from Apple's documented examples, and on a throwaway
keychain. Nothing reaches an Apple host; no `sudo`, no real key, no install.

- **The check.** `/usr/bin/python3 -I /Users/you/Summercloude/claude-agents/tools/submission_check.py --self-test`.
  Look for: the strict-mode cases (an override, an escape, a direction mark, a stale App Review row, a wrong send code,
  a malformed price row) each refused, and "self-test PASS".
- **Every gate refuses.** In the tool's tests each gate is made to fail in turn: no terminal; a tool that isn't the
  installed copy; a newer check in the repository; each strict-mode refusal; the keychain already unlocked (the run
  still locks it and asks for the passphrase); Apple's state changed between the two checks; a version already
  READY_FOR_SALE; a purchase not approved; no approval line; a typed answer other than the version; an App ID not on the
  list; a key whose first call gets 404 or 403 for the record's app. Look for: each run stops at that gate, names it,
  and the stand-in logs no write.
- **A good send.** A clean sample record. Look for: the confirm screen lists every change old to new and the code's
  first 16 characters (64 bits, from the security review, DETAILS §3); a missing version is created only after the
  typed version and shows as new on the confirm screen; the stand-in then holds exactly the send set, with no build
  chosen and no review submission; the read-back passes; a run file is written; the full check passes again; the last
  line reads "Then in App Store Connect: choose build 1.6 (12) and click Submit for Review."
- **Run it yourself:** `/usr/bin/python3 -I /Users/you/Summercloude/claude-agents/tools/store-send/tests/test_store_send.py`.
  Look for "store-send tests: PASS" (118 cases on 29 Nov 2026, from 72).
- **The individual key.** Look for: the stand-in accepts only a token with `sub` "user" and no `iss`, and refuses a
  team key's token; a stored item with an issuer (also an empty or null one) is refused at gate 5 with no request
  sent; `submit` without `--stop-before-review` stops before the passphrase prompt with no request sent.
- **The write list.** In the tests a test-build-only command sends requests through the real list. Look for: a build
  relationship on an allowed path, choosing the build, review submissions, another version's (another app's) ids, the
  live app information, a release type other than Manually, a query on a write, a lower-case method, `..`, an
  attribute off the list, an image the run didn't make, a /v2/ write, purchases and prices are each refused before
  sending; the stand-in sees only the two allowed writes.
- **The failure paths** (DETAILS §6), each against the stand-in. Look for:
  - Apple refuses a change mid-way (400, 401, 403, 409, 422) or answers 429: it stops at that request, sends nothing
    more, reads back, writes the run file, submits nothing.
  - A screenshot ends `FAILED`: its placement is deleted before its asset, and the run stops.
  - A re-run: placements are made to match the send set, never added on top; a group never holds more than 10.
  - The read-back differs: no submit, and the run file lists each difference.
  - A submission already waiting in App Store Connect: refused at gate 7, nothing written. If the record changes, a new run needs a new code and a new yes; an unchanged record keeps its code and that day's Sending row.
  - A screenshot swapped after the check: refused, nothing uploaded.
  - The Python path the tool pins has moved: it refuses at start.
- **`setup`** against the stand-in, on a throwaway keychain. Look for: no Issuer ID asked; a fresh 0700 folder; the
  key file gone after it is stored; only status codes printed, "Certificates call: HTTP 403. Bundle IDs call: HTTP
  403. Profiles call: HTTP 403."; with any of the three answering 200 (or certificates 401), or the app check failing:
  exit non-zero, nothing ever stored, "Revoke the key now"; a file not named for the typed Key ID, a malformed Key
  ID, a kill (TERM, with a subfolder in the download folder) or Control-C (INT) at the last prompt, or a kill while a
  signing call is held open: no file, no folder, no item; a keychain already holding a key: refused before the
  download steps are shown.
- **Secrets and hardening.** Look for: no key, key ID, issuer ID, token or upload address in anything printed or
  written; an injected library ignored; `lldb -p` refused; gate 2 refusing a start with `CFNETWORK_DIAGNOSTICS` set.
- **The keychain.** Look for: the tool reads its item with no window; `security` and a rebuilt tool get a window; with
  both names present after a kill, the tool uses the one that trusts it and no window appears; a planted third item
  makes it refuse; another program deleting the item while the keychain is open gets a window or fails.

**Owner, in order** (these need his hands):
1. In Terminal, once: the steps that settle the tool's start-up settings (names only, never values), and the install
   proofs in a throwaway repository, which run as root with his Mac password. Look for: no marker file appears, also
   with `xcode-select` pointed elsewhere, and every tool the install ran is a root-owned file under
   `/Library/Developer/CommandLineTools` or `/usr/bin/codesign`, `/usr/bin/shasum` (DETAILS §11.5).
2. Before installing this version, delete store-send's keychain. It holds only the team key, already revoked on
   25 Nov; this version refuses a team-key item at gate 5, so the install's re-bind would stop on it:
   `/usr/bin/security delete-keychain /Users/you/Library/Keychains/store-send.keychain-db`.
3. Install the new commit with his Mac password (the same root-owned steps as 25 Nov, new hashes).
4. Run `store-send setup`; while it waits, signed in as the store-send user, make the key in that user's profile (the name
   at the top right → Individual API Key) and save it into the folder it names. Expect "Certificates call: HTTP 403. Bundle IDs
   call: HTTP 403. Profiles call: HTTP 403."; anything else means it has already deleted the key: revoke it. Then
   check Google Drive's Bin and computer backups for the key file's name; if a copy reached any cloud, revoke and
   remake the key at once.
5. First real use, read only: `store-send look --record /Users/you/Summercloude/DualCamera/DualCameraIOS/Store/submissions/1.5/ios.md`,
   then `look --all-apps`. They send nothing; a "can't see" there is a read the new key's roles don't allow.
6. Dual Camera 1.6: in Xcode, Validate App, then Distribute App; `submit --stop-before-review`; then, in App Store
   Connect, he chooses the build and clicks Submit for Review.

## Gotchas

- **Owner's two safety rules:** "store-send never shows a keychain window; Deny any window that names its key"
  (DETAILS §4.3), and "type the passphrase only in the window where you pasted the command" (DETAILS §5). A program
  running as him could fake a password window; reading every change is the last guard.
- Upload stays in Xcode: Validate App, then Distribute App (studio rule of 21 Nov 2026).
- store-send takes no team key: a team key reaches every app (Apple: "app access can't be limited for an API key",
  DETAILS §2), and the 25 Nov one reached signing certificates. The individual key acts with its user's roles.
- Not proved until Owner runs it: the real token against Apple (the stand-in proves only our reading of Apple's
  format), and whether a Marketing user's key may write review notes and screenshots through the asset library
  (Apple's role pages name "App Store assets" and "localized app information", not these exact endpoints). A refusal
  there stops the run with a run file; nothing can be submitted. Also open (plan of 29 Nov): whether Developer is
  needed, All Apps or the six listed apps.
- Unsourced, picked in the build: the id characters the write list accepts in a path (letters, digits, hyphens, up to
  64). If one of Apple's real ids holds anything else, the run stops at the write list before sending; widen it then.
- Undo (DETAILS §7): after `--stop-before-review`, customers see nothing; fix the record and run it again. In review:
  `withdraw` or Remove from Review, and review starts over. Release can't be undone; Apple: "You can't cancel this
  request." It stays its own command. `setup`: revoke the key and delete the tool's keychain file.
- A record with an override, or with a purchase that is new, changed or not yet approved, goes by hand.
- A kill between unlock and lock leaves the keychain open until its idle lock; the item still trusts only the tool.
- Unsourced, picked in the build: 3 tries for a failed screenshot part, and polling every 3 seconds for up to 5
  minutes.
- Built, tested and checked in the build's security review: DETAILS §16 (App IDs compared, never names; only the
  studio's App IDs accepted; a deleted key).
- **security-reviewer, 24 Nov 2026, on the six-app list** (2 medium, 5 low): fixed in the build of that day. Each app is tied to
  its own repository in the manifest (another app's, a copy or a worktree is refused); the installer runs only as
  `/private/var/root/store-send-install.sh`, a copy whose hash Owner compares; the app list takes plain characters only. A
  subscription still goes by hand, and its row is never dropped. Easy Keyboard's and Invoice Aide's IDs are confirmed by Apple's
  names in `look --all-apps`. The steps: `OWNER-STEPS.md`, written for one commit by `make_steps.py`. A program already running as
  Owner could imitate his Terminal while he types his Mac password; the steps make that harder and can't close it.
- The check also refuses a name, English subtitle or price that differs from `features/DECIDED.md`; in this tool's run the list must
  be the repository's own committed one (24 Nov 2026).
- Every command that starts the tool begins with `/usr/bin/env -u FPATH -u OSLogRateLimit`. macOS 27 gives programs it starts
  `OSLogRateLimit` (check: `launchctl print system/com.apple.logd` shows `OSLogRateLimit => 64`), Homebrew's `brew shellenv` exports
  `FPATH`, and gate 2 refuses names not on its list (Owner's install, 25 Nov 2026). Security-reviewer, that day: nothing weakened, the list stays as it is.
  Apple's `/usr/bin/python3` adds `CPATH`, `LIBRARY_PATH`, `SDKROOT` and `MANPATH` itself, so a check of the Terminal's names uses the Command Line Tools' python.
- `setup` deletes the downloaded file on every way out, so a mistyped Key ID needs a new key (25 Nov 2026: another row's ID was
  typed and Apple answered 401; the stored key had to be revoked and remade). Since 29 Nov the file's name must contain the Key ID
  typed, so a typo is caught before anything is stored or sent. A SIGKILL can't be caught; the file then stays in its private
  0700 folder under `/private/tmp` until the Mac restarts.
- Owner, 24 Nov 2026: "you are not allow to click the submission button, i will need to review and click myself,". Since 29 Nov
  the tool can't submit at all: `submit` needs `--stop-before-review`, and the write list refuses review submissions.
