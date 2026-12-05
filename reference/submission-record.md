# <App> <version> (<build>), <platform>: submission record

Template: copy to `Store/submissions/<version>/<platform>.md` (platform: `ios` for iPhone and iPad with any Watch
app inside, `mac`, `tvos`, `visionos`). The process: `claude-agents/reference/submission-process.md`. Check it with
`/usr/bin/python3 -I /Users/you/Summercloude/claude-agents/tools/submission_check.py --record <this file>`;
`--draft` prints the sentence-map rows still missing. A worked example: `PlainTextEditor/Store/submissions/1.1/ios.md`.
A reply to App Review after a rejection has its own template: `claude-agents/reference/submission-reply.md`.

Never put a password, key, token, phone number or demo account's address here: name where it's kept.

## Header
- App: <name>
- App ID: <Apple ID of the app, from App Store Connect; empty for a new app>
- Platform: <ios | mac | tvos | visionos>
- Version: <1.2>
- Build: <13>
- Store country: us
- Languages: <en-US, and every other language the version has in App Store Connect>
- First version: <yes for an app's first version, which has no What's New; otherwise no>
- Public addresses: <only an email address published on the app's own pages, if a field names one>
- Status: <draft | submitted <date> | approved <date> | released <date>>

(For a TestFlight build, the header alone is enough for the archive gate.)

## What changed since <the last approved version>
- <one line per change>

## Live state
| Item | Value | Source | Date |
|---|---|---|---|
| Price | read from Apple's lookup at each run (a new app: Owner's picture of the price page, e.g. "Free" or "US$4.99") | the lookup | — |
| Purchase <product ID> | <status>; <the version it's attached to>; Family Sharing <on or off> | Owner's picture of the product's page | <YYYY-MM-DD> |
| Release option | <Manually release / Automatically release> | Owner's picture of the version page | <YYYY-MM-DD> |

## App-level items
| Item | Value | Last proved | Source |
|---|---|---|---|
| App Privacy | <Data Not Collected / …> | <YYYY-MM-DD> | <Owner's picture> |
| Age rating | <4+> | <YYYY-MM-DD> | <Apple's lookup or picture> |
| Trader status (EU) | <trader / not a trader> | <YYYY-MM-DD> | <Owner's picture> |
| Regional declarations | <…> | <YYYY-MM-DD, or "due YYYY-MM-DD"> | <…> |
| Accessibility (Nutrition Labels) | <set / not set (voluntary)> | <YYYY-MM-DD> | <Owner's picture> |

## Purchases
| Product ID | Price (US$) | Words that name it |
|---|---|---|
| <com.example.app.unlock> | <8.99> | <its display name, and any other name the pages use for it; never a generic word such as "unlock"> |

## Web pages
| Page | URL |
|---|---|
| Marketing | <https://…/app/> |
| Support | <https://…/app/support> |
| Privacy policy | <https://…/app/privacy-policy> |
| Terms | <https://…/app/terms> |

## Fields

One heading per field and language, exactly as below, each followed by one fenced block holding the text exactly as
it will be pasted. Every language in the Header needs its name, subtitle, keywords, promotional text, description,
screenshot captions and (after the first version) What's New; the record needs the review notes once; each purchase
needs its display name and description here or in another platform's record of the same version. Field names: Name, Subtitle, Keywords, Promotional text, Description, What's New, Screenshot
captions (one caption per line), Review notes, Purchase display name: <product ID>, Purchase description: <product
ID>, Purchase review notes: <product ID>.

### Name (en-US)
```text
<name>
```

### Description (en-US)
```text
<description>
```

## Apple quotes
| ID | Quote | Source | Read | Allows |
|---|---|---|---|---|
| Q1 | "<Apple's exact words>" (<guideline>) | <https://developer.apple.com/…> | <YYYY-MM-DD> | <what it allows> |

## Claims
| ID | Claim | Source | Proof |
|---|---|---|---|
| C1 | <what the listing says is true> | <the code or setting that makes it true> | <the test, check or picture that shows it, with its date; "not proved: …" fails> |

## Sentence map
| Field | Sentence | Claim | Allowed by |
|---|---|---|---|
| Description (en-US) | <one sentence, exactly as the check splits it> | <C1, or "no claim"> | <Q1 if it holds a price word, else —> |

## Rule questions
| Question (exact words sent) | Answer | Quote | Source | Read |
|---|---|---|---|---|

## Screenshots
| File | SHA-256 | Captured by | Language | Display | Position |
|---|---|---|---|---|---|
| `<path from the repo's root>` | `<shasum -a 256>` | <the command that captured it, and the date> | <en-US> | <Apple's display group, e.g. IPHONE_DYNAMIC_ISLAND_LARGE_PROFILE> | <1 to 10> |

## App Review check
The App Review checker reads this record and the check's output before anything is pasted. Its VERDICT line goes in
a new row at the bottom (READY, NOT READY or READY WITH RISKS); the check reads only the bottom row.
`--fingerprint --record <this file>` prints the row. A text changed later needs a new read and a new row.

| Verdict | Date | Fingerprint | Report |
|---|---|---|---|
| <its verdict line, e.g. READY WITH RISKS (2)> | <YYYY-MM-DD> | <16 hex digits from `--fingerprint`> | <where the checker's report is kept> |

## Overrides
| Item | Reason | Owner's words | Date |
|---|---|---|---|

## Sending
Owner's yes for the sending tool (`claude-agents/reference/submission-process.md`, part G): one row per yes, at the
bottom, with the send code from `submission_check.py --strict --send-code`. A text changed after his yes changes the
code, so the tool refuses.

| Command | Date | Owner's words | Send code |
|---|---|---|---|

## At release
- <what must change on release day: web pages, records, a second run of the check>

A price change on release day, if any, in this exact form (the strict check reads it):

| Item | Value | When | Owner's words | Date |
|---|---|---|---|---|
| Price at release | US$ <amount> | from release day | "<Owner's words>" | <YYYY-MM-DD> |
