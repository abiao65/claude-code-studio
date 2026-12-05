<!-- Test case: a frozen copy of Easy Notes 1.1's iPhone and iPad record (18 Nov 2026), with example.com pages, a test screenshot, and the open items filled in. Never edit it to make a test pass. -->
# Easy Notes 1.1 (12), iPhone and iPad (the Apple Watch app inside): submission record

The process: `claude-agents/reference/submission-process.md`. Checked by
`/usr/bin/python3 -I /Users/you/Summercloude/claude-agents/tools/submission_check.py --record "Store/submissions/1.1/ios.md"`.
Written 18 Nov 2026, after Submit (the process started that day): a fail here is told to Owner at once.

## Header
- App: Easy Notes
- App ID: 6826717180
- Platform: ios
- Version: 1.1
- Build: 12
- Store country: us
- Languages: en-US
- First version: no
- Status: rejected 17 Nov 2026 under 1.1.6 at US$8.99; resubmitted 17 Nov 2026 once the price was Free

Languages: English (U.S.) only, as in `Store/metadata.md`; to be confirmed by Owner's picture of the version's language menu.

## What changed since 1.0
- A free download: 3 notes and 2 folders free; one unlock, paid once, for every device and the family.
- Everyone who got Easy Notes before 1.1 stays unlocked (`EarlierBuyer`).
- A welcome at a new user's first launch, then the unlock window.
- Apple's rating request after some use, and Rate Easy Notes in the menus.
- iCloud Keychain's setting named "Passwords", as Apple names it now.
- Screenshot card 6: "Write offline" (was "Works offline").

## Live state
| Item | Value | Source | Date |
|---|---|---|---|
| Price | read from Apple's lookup at each run | the lookup | — |
| Purchase com.summercloude.plaintexteditor.unlock | Waiting for Review; in this submission; Family Sharing on | Owner's picture of the product's page | 2026-11-18 |
| Release option | Automatically release | a picture | 2026-11-18 |

## App-level items
| Item | Value | Last proved | Source |
|---|---|---|---|
| App Privacy | Data Not Collected | 2026-10-28 | entered by Owner as written (`Store/metadata.md`); 1.1's purchase goes through Apple, and Apple: "You are not responsible for disclosing data collected by Apple" |
| Age rating | 4+ | 2026-11-18 | Apple's lookup (`contentAdvisoryRating`), 18 Nov 2026 |
| Trader status (EU) | trader | 2026-11-18 | a picture |
| Regional declarations (China mainland) | Security Assessment No, AI Generated or Synthetic Content No: still to be entered | due 2027-01-31 | TEST-LEDGER, China row |
| Accessibility (Nutrition Labels, voluntary) | not set | 2026-11-18 | a picture |

## Purchases
| Product ID | Price (US$) | Words that name it |
|---|---|---|
| com.summercloude.plaintexteditor.unlock | 8.99 | Unlock Easy Notes |

## Web pages
| Page | URL |
|---|---|
| Marketing | https://example.com/app/ |
| Support | https://example.com/app/support |
| Privacy policy | https://example.com/app/privacy-policy |
| Terms | https://example.com/app/terms |

## Fields

### Name (en-US)
```text
Easy Notes: Plain Text Editor
```

### Subtitle (en-US)
```text
Simple Notepad, Memo, Offline
```

### Keywords (en-US)
```text
encrypted,private,local,quick,jot,scratchpad,minimal,notebook,folders,pad,lightweight,sync,watch
```

### Promotional text (en-US)
```text
Just your words, in plain text. Every note encrypted and saved as you type. Start free, then pay once to unlock everything.
```

### Description (en-US)
```text
Simple plain text notes for your iPhone, iPad and Apple Watch. Free with 3 notes and 2 folders; unlock once, with an in-app purchase, for as many as you like.

WHY EASY NOTES
• Plain text only, no formatting.
• Simple to use and lightweight.
• Your spelling stays as typed, with autocorrect and smart quotes off.
• Saves as you type, so no work is lost.
• Opens to a new note, ready to type.
• Copy, paste, undo and redo buttons at the top of the note.
• A white page, or dark in Dark Mode.
• Folders and subfolders: drag a folder to arrange it or put it inside another.
• On iPad, drag a note onto a folder in the sidebar.
• Search across all your notes, or highlight words inside one with Find in Note.
• Word and character count.
• Move or delete several notes at once.
• Recently Deleted keeps notes for 30 days.
• Writing works offline, with per-note encryption.
• Optional iCloud sync across your iPhone, iPad, Mac and Apple Watch, every note still encrypted.
• Import text files, and export any note as a .txt file.

ON YOUR WRIST
• Read your notes and add new ones on Apple Watch.
• To see notes from your iPhone, iPad or Mac, turn on iCloud sync in Easy Notes on your Apple Watch and on that device.

FREE TO START
• Write up to 3 notes and make up to 2 folders free, with every feature.
• For as many notes and folders as you like, unlock Easy Notes once with an in-app purchase.
• One unlock covers your iPhone, iPad, Mac and Apple Watch on the same Apple Account, and your family with Family Sharing.
• Bought Easy Notes before version 1.1? It stays unlocked for you. If it ever asks you to unlock, contact Easy Notes Support.

Website: https://example.com/app/
Terms of Use: https://example.com/app/terms
Privacy Policy: https://example.com/app/privacy-policy
```

### What's New (en-US)
```text
• Easy Notes is now free to download.
• Write up to 3 notes and 2 folders free.
• Unlock once for as many as you like, on all your devices.
• Bought Easy Notes before? It stays unlocked for you.
• New: Rate Easy Notes in the menu.
```

### Screenshot captions (en-US)
```text
Simple notepad
Lightweight text editor, no formatting.
Easy to write
Opens to a new note, saves as you type.
Quick to use
Copy, paste, undo, redo at the top.
Organized
All notes in one place, with search.
Private
Every note encrypted with its own key.
Write offline
Your notes are always on your iPhone.
Your notes are always on your iPad.
```

### Review notes
```text
Easy Notes is a plain text notepad for iPhone, iPad and Apple Watch. Each note is encrypted on the device with its own key. No account, no server of ours. App Privacy: Data Not Collected.

WHAT'S NEW IN 1.1
• Free to download, with 3 notes and 2 folders free.
• One in-app purchase, "Unlock Easy Notes" (non-consumable, universal), removes the limit. It is submitted with this version.
• People who bought 1.0 keep everything (the app reads AppTransaction). Sandbox copies, yours included, count as new users, so you will see the limit.
• Two old subscriptions (yearly, monthly) were never released and are not used.

HOW TO TEST THE UNLOCK
1. The first launch may show two welcome screens, then the unlock window. "Start with 3 free notes" or a swipe down closes it.
2. Write 3 notes, tapping New Note for each.
3. Tap New Note again: the note shows "Unlock Easy Notes…".
4. Tap it and buy with your sandbox account. The limit lifts at once. Restore Purchase is in the same window.
The window also opens from ••• > Unlock Easy Notes… on the Folders screen. On Apple Watch, New Note after 3 notes says to unlock on the iPhone.

OTHER NOTES
• iCloud sync is off until turned on in Settings. The remote notifications background mode is only for CloudKit's silent sync notices; the app never shows a notification.
• Import and Export use Apple's Files picker, so the app reads or saves only files the person picks.
```

### Purchase display name: com.summercloude.plaintexteditor.unlock (en-US)
```text
Unlock Easy Notes
```

### Purchase description: com.summercloude.plaintexteditor.unlock (en-US)
```text
As many notes and folders as you like
```

### Purchase review notes: com.summercloude.plaintexteditor.unlock
```text
Easy Notes is free with 3 notes and 2 folders. This one-time purchase removes the limit on every device. To find it: write 3 notes, then tap New Note; or ••• > Unlock Easy Notes… on the Folders screen (on a Mac, Easy Notes > Unlock Easy Notes…). A fresh install's first launch may also show it after two welcome screens. People who bought Easy Notes 1.0 have no limit and don't see it; every sandbox copy, App Review's included, does.
```

## Apple quotes
| ID | Quote | Source | Read | Allows |
|---|---|---|---|---|
| Q1 | "make sure your app description, screenshots, and previews clearly indicate whether any featured items, levels, subscriptions, etc. require additional purchases." (2.3.2) | https://developer.apple.com/app-store/review/guidelines/ | 2026-11-18 | the description saying what's free and what needs the purchase |
| Q2 | "If your business model isn't obvious, make sure to explain in its metadata and App Review notes." (section 3, Business) | https://developer.apple.com/app-store/review/guidelines/ | 2026-11-18 | explaining the free download with one purchase, and who already has it |
| Q3 | "Consider using this to share the latest news about your app, such as limited-time sales or upcoming features." (promotional text) | https://developer.apple.com/app-store/product-page/ | 2026-11-18 | price news in the promotional text |
| Q4 | "Apps must clearly describe new features and product changes in their "What's New" text." (2.3.12) | https://developer.apple.com/app-store/review/guidelines/ | 2026-11-18 | What's New saying the app is now free with a purchase |

Apple doesn't say whether "free to download" itself is allowed in these fields (rule question 2: not found). These
quotes require the description, metadata and What's New to say what needs a purchase and what changed; they're the
basis for each line that names a price word. Not found is never permission: the next version's wording is planned
without "free" where it isn't needed (see "At release").

## Claims
| ID | Claim | Source | Proof |
|---|---|---|---|
| C1 | Plain text only, no formatting | `PlainTextView.swift` (`isRichText = false`), `NoteTextView` | feature map, "Plain text, saved as you type": Mac checks 8 Nov 2026, real taps 9 Nov 2026 |
| C2 | Saves as you type | `NoteVault.edit` | as C1 |
| C3 | Every note encrypted on the device with its own key | `NoteCrypto`, `KeychainKeyStore` | `NoteCryptoTests`; feature map, "Every note encrypted with its own key", 9 Nov 2026 |
| C4 | iPhone and iPad: autocorrect, spelling fixes and smart quotes off | `NoteTextView` typing settings | feature map, "No typing help, AI tools or Services", 9 Nov 2026 |
| C5 | Mac: text stays exactly as typed, no autocorrect | `EditorSetup.swift` (`EditorTyping`) | `EditorSetupTests`; feature map, same row, 9 Nov 2026 |
| C6 | Opens to a new note | `NotesModel` (`ReturnRule.opensNewNote`), `ContentView.start` | feature map, "Opens to a new note", 9 Nov 2026 |
| C7 | Copy, paste, undo and redo at the top (the note's top bar on iPhone and iPad; one click on the Mac's top strip) | `NoteScreen`, `MainToolbar` | feature map, "Copy, Paste, Undo and Redo buttons", 9 Nov 2026 |
| C8 | A white page, or dark in Dark Mode | `EditorView.swift` (`textBackgroundColor`), `NoteTextView` | real taps `testDarkMode`, 9 Nov 2026 run; the Mac's picture `Store/website/easy-notes-dark.png` |
| C9 | Folders and subfolders; drag a folder to arrange it or put it inside another | `FolderList`, `FolderListView`, `DropRule` | feature map, "Folders and subfolders" and "Arrange folders by dragging", 9 Nov 2026 |
| C10 | Drag notes onto a folder (Mac; the iPad's sidebar) | `FolderListView`, `FolderList` | feature map, "Move notes and folders", 9 Nov 2026 |
| C11 | Search across all notes with matching words marked; Find in Note | `NoteSearch`, `NoteScreen` | feature map, "Search every note" and "Find in a note", 9 Nov 2026 |
| C12 | Word and character count; text size on the Mac | `WordCount`, Settings' text size | feature map, "Word and character counts" 9 Nov, "Text size" 8 Nov 2026 |
| C13 | Move or delete several notes at once | `ListSelection` | feature map, "Select several notes or folders", 9 Nov 2026 |
| C14 | Recently Deleted keeps notes for 30 days | `RecentlyDeleted`, `DeletedNotesSweep` | `RecentlyDeletedTests`; feature map, 9 Nov 2026 |
| C15 | Writing works offline; the notes are kept on the device | the notes file on the device (`EncryptedNotes.store`); iCloud sync off until turned on (`SyncRules`) | `SyncRulesTests`; every built-in and real-tap check writes with sync off |
| C16 | Optional iCloud sync across devices, every note still encrypted | `NotesSync`, `docs/sync-plan.md` | the iCloud check, 18 of 18, 6 Nov 2026; Owner's real copies, a note from each device opened on another, 6 Nov 2026 ("All opened") |
| C17 | Import text files; export any note as a .txt file | `TextImport`, `NoteImporter`, `NoteExport`, `Sources/iOS/ImportExport.swift` | feature map, "Import text files" and "Export a note as a text file", 9 Nov 2026 |
| C18 | Apple Watch: read notes and add new ones; another device's notes need iCloud sync on both | `Sources/Watch` (`WatchRootView`) | feature map, "Apple Watch: list, new note, delete", 6 Nov 2026 |
| C19 | Mac: keep a note on top of other windows | `MainKeepOnTop`, `NoteWindowKeepOnTop` | feature map, "Keep on Top (Mac)", 8 Nov 2026 |
| C20 | The app is free to download | the store's price | Apple's lookup at each run of this check; set to Free by Owner, 17 Nov 2026 |
| C21 | Free: 3 notes and 2 folders, with every feature | `FreeLimit` (`Access.swift`) | `AccessTests`, `FreeLimitVaultTests`; real taps `FreeLimitTests`, 15 Nov 2026 |
| C22 | One in-app purchase lifts the limit at once; Restore is in the same window | `AccessStore` (`com.summercloude.plaintexteditor.unlock`), `UnlockView` | `AccessStoreKitTests` in Apple's local StoreKit test session (buy, Ask to Buy, refund, Restore, bought elsewhere); real taps `FreeLimitTests`, 15 Nov 2026. Still open: a real purchase of build 12 in TestFlight (TEST-LEDGER) |
| C23 | One unlock covers iPhone, iPad, Mac and Apple Watch on the same Apple Account | Apple's universal purchase (one app ID on every platform, `project.yml`); the Watch runs the same `AccessStore` | a test: a purchase on one device read on another, and the Watch lifting its limit after a purchase on the iPhone (TestFlight, build 12; TEST-LEDGER) |
| C24 | The family gets the unlock through Family Sharing | Family Sharing on for the product (Owner's picture, 18 Nov 2026); `AccessStore.ownsUnlock` counts any verified entitlement for the product, whoever bought it | traced in the code, 18 Nov 2026; not tried with a family member |
| C25 | Bought before 1.1: stays unlocked | `EarlierBuyer` (first download before 14 Nov 2026 14:00 UTC, or a first version older than 1.1) | `AccessTests` (the rule's cases); real taps `FreeLimitTests/testAnEarlierBuyerHasNoLimit`, 15 Nov 2026. What Apple's record shows a real buyer can't be seen before release (`features/earlier-buyers.md`) |
| C26 | An earlier buyer asked to unlock gets help from Easy Notes Support | the support page (`HelpLinks`) | the support page live, read 18 Nov 2026 |
| C27 | Rate Easy Notes in the menu | `HelpLinks.writeReview`; the ••• menu, Help on a Mac | `HelpLinksTests`; real taps `FreeLimitTests/testTheMenuOffersUnlockAndRating`, 15 Nov 2026 |
| C28 | A first launch may show two welcome screens, then the unlock window; "Start with 3 free notes" closes it (Escape too, on a Mac; a swipe down on iPhone and iPad) | `WelcomeFlow`, `WelcomeRule` | `WelcomeRuleTests`; real taps `WelcomeTests`, 15 Nov 2026; the Mac's `PTE_WELCOME_CHECK`, 15 Nov 2026 |
| C29 | At the limit the New Note shows "Unlock Easy Notes…" and takes no typing | `AtLimitView`, `NoteVault.mayStartWriting` | real taps `FreeLimitTests/testAFreeUserWritesUpToTheLimit`, 15 Nov 2026; the Mac's pictures (`features/free-limit.md`) |
| C30 | The unlock window also opens from ••• on the Folders screen (Easy Notes > Unlock Easy Notes… on a Mac) | the ••• menu; the Mac's app menu | real taps `FreeLimitTests/testTheMenuOffersUnlockAndRating`, 15 Nov 2026; the Mac's `PTE_MENU_REPORT` (`features/free-limit.md`) |
| C31 | The Watch's New Note past the limit says to unlock on the iPhone | `WatchRootView` (the free limit's message) | `PTE_WATCH_CHECK` with `PTE_ACCESS=new` on a watchOS 27.2 simulator, 18 Nov 2026 14:56: 8 of 8 PASS, "a free user with 4 notes: New Note says to unlock on the iPhone" among them. The Watch Dev copy run was built 16 Nov from 1fa1701 (the 1.1 (12) commit); `git diff 1fa1701 c37f265 -- Sources project.yml` is empty, so it is build 12's code. Traced: at the limit `WatchRootView`'s New Note opens `WatchWords.atLimit` |
| C32 | Test copies, App Review's included, count as new users | `EarlierBuyer` (sandbox and Xcode copies count as new) | `AccessTests`; `AccessStoreKitTests.aTestCopyIsAFreeUserAndThePriceLoads` |
| C33 | The unlock is non-consumable and universal, submitted with the iPhone and iPad 1.1 | App Store Connect, the product's page | Owner's picture of the unlock's page, 18 Nov 2026 (Waiting for Review, in the iPhone and iPad submission); the product's type: CLAUDE.md, "The unlock" (made 16 Nov 2026) |
| C34 | Two old subscriptions were never released and aren't used | App Store Connect (removed from review 5 Nov 2026); the store copies can ask for no product but the unlock | `release_checks`, `release_checks_ios` (`build.sh`), run on the 1.1 (12) archives |
| C35 | No account and no server of ours; App Privacy: Data Not Collected | no sign-in anywhere; the only network use is Apple's (CloudKit, StoreKit) | App Privacy as entered, 28 Oct 2026; the permissions pinned by `release_checks` |
| C36 | iCloud sync is off until turned on in Settings | `SyncRules` | `SyncRulesTests` |
| C37 | Push notifications only for CloudKit's silent sync notices; the app never shows a notification | the entitlements and background mode; no notification request in the code | `release_checks` (the permissions list); traced 18 Nov 2026: no `UNUserNotificationCenter` or `requestAuthorization` in `Sources` |
| C38 | Import and Export touch only files the person picks | Apple's open and save dialogs and Files picker; the user-selected read/write permission only | `release_checks` (sandbox permissions); `PTE_IMPORT_CHECK`, `PTE_EXPORT_CHECK`; the real-tap Export tests |

## Sentence map
| Field | Sentence | Claim | Allowed by |
|---|---|---|---|
| Name (en-US) | Easy Notes: Plain Text Editor | C1 | — |
| Subtitle (en-US) | Simple Notepad, Memo, Offline | C15 | — |
| Promotional text (en-US) | Just your words, in plain text. | C1 | — |
| Promotional text (en-US) | Every note encrypted and saved as you type. | C3, C2 | — |
| Promotional text (en-US) | Start free, then pay once to unlock everything. | C20, C21, C22 | Q3 |
| Description (en-US) | Simple plain text notes for your iPhone, iPad and Apple Watch. | C1, C18 | — |
| Description (en-US) | Free with 3 notes and 2 folders; unlock once, with an in-app purchase, for as many as you like. | C20, C21, C22 | Q1, Q2 |
| Description (en-US) | WHY EASY NOTES | no claim | — |
| Description (en-US) | Plain text only, no formatting. | C1 | — |
| Description (en-US) | Simple to use and lightweight. | no claim | — |
| Description (en-US) | Your spelling stays as typed, with autocorrect and smart quotes off. | C4 | — |
| Description (en-US) | Saves as you type, so no work is lost. | C2 | — |
| Description (en-US) | Opens to a new note, ready to type. | C6 | — |
| Description (en-US) | Copy, paste, undo and redo buttons at the top of the note. | C7 | — |
| Description (en-US) | A white page, or dark in Dark Mode. | C8 | — |
| Description (en-US) | Folders and subfolders: drag a folder to arrange it or put it inside another. | C9 | — |
| Description (en-US) | On iPad, drag a note onto a folder in the sidebar. | C10 | — |
| Description (en-US) | Search across all your notes, or highlight words inside one with Find in Note. | C11 | — |
| Description (en-US) | Word and character count. | C12 | — |
| Description (en-US) | Move or delete several notes at once. | C13 | — |
| Description (en-US) | Recently Deleted keeps notes for 30 days. | C14 | — |
| Description (en-US) | Writing works offline, with per-note encryption. | C15, C3 | — |
| Description (en-US) | Optional iCloud sync across your iPhone, iPad, Mac and Apple Watch, every note still encrypted. | C16 | — |
| Description (en-US) | Import text files, and export any note as a .txt file. | C17 | — |
| Description (en-US) | ON YOUR WRIST | no claim | — |
| Description (en-US) | Read your notes and add new ones on Apple Watch. | C18 | — |
| Description (en-US) | To see notes from your iPhone, iPad or Mac, turn on iCloud sync in Easy Notes on your Apple Watch and on that device. | C18, C16 | — |
| Description (en-US) | FREE TO START | no claim | Q1 |
| Description (en-US) | Write up to 3 notes and make up to 2 folders free, with every feature. | C21 | Q1, Q2 |
| Description (en-US) | For as many notes and folders as you like, unlock Easy Notes once with an in-app purchase. | C22 | Q1 |
| Description (en-US) | One unlock covers your iPhone, iPad, Mac and Apple Watch on the same Apple Account, and your family with Family Sharing. | C23, C24 | — |
| Description (en-US) | Bought Easy Notes before version 1.1? | C25 | Q2 |
| Description (en-US) | It stays unlocked for you. | C25 | — |
| Description (en-US) | If it ever asks you to unlock, contact Easy Notes Support. | C26 | — |
| Description (en-US) | Website: https://example.com/app/ | no claim | — |
| Description (en-US) | Terms of Use: https://example.com/app/terms | no claim | — |
| Description (en-US) | Privacy Policy: https://example.com/app/privacy-policy | no claim | — |
| What's New (en-US) | Easy Notes is now free to download. | C20 | Q4, Q2 |
| What's New (en-US) | Write up to 3 notes and 2 folders free. | C21 | Q4, Q2 |
| What's New (en-US) | Unlock once for as many as you like, on all your devices. | C22, C23 | — |
| What's New (en-US) | Bought Easy Notes before? | C25 | Q4, Q2 |
| What's New (en-US) | It stays unlocked for you. | C25 | — |
| What's New (en-US) | New: Rate Easy Notes in the menu. | C27 | — |
| Screenshot captions (en-US) | Simple notepad | no claim | — |
| Screenshot captions (en-US) | Lightweight text editor, no formatting. | C1 | — |
| Screenshot captions (en-US) | Easy to write | no claim | — |
| Screenshot captions (en-US) | Opens to a new note, saves as you type. | C6, C2 | — |
| Screenshot captions (en-US) | Quick to use | no claim | — |
| Screenshot captions (en-US) | Copy, paste, undo, redo at the top. | C7 | — |
| Screenshot captions (en-US) | Organized | no claim | — |
| Screenshot captions (en-US) | All notes in one place, with search. | C11 | — |
| Screenshot captions (en-US) | Private | no claim | — |
| Screenshot captions (en-US) | Every note encrypted with its own key. | C3 | — |
| Screenshot captions (en-US) | Write offline | C15 | — |
| Screenshot captions (en-US) | Your notes are always on your iPhone. | C15 | — |
| Screenshot captions (en-US) | Your notes are always on your iPad. | C15 | — |
| Review notes | Easy Notes is a plain text notepad for iPhone, iPad and Apple Watch. | C1, C18 | — |
| Review notes | Each note is encrypted on the device with its own key. | C3 | — |
| Review notes | No account, no server of ours. | C35 | — |
| Review notes | App Privacy: Data Not Collected. | C35 | — |
| Review notes | WHAT'S NEW IN 1.1 | no claim | — |
| Review notes | Free to download, with 3 notes and 2 folders free. | C20, C21 | — |
| Review notes | One in-app purchase, "Unlock Easy Notes" (non-consumable, universal), removes the limit. | C22, C33 | — |
| Review notes | It is submitted with this version. | C33 | — |
| Review notes | People who bought 1.0 keep everything (the app reads AppTransaction). | C25 | — |
| Review notes | Sandbox copies, yours included, count as new users, so you will see the limit. | C32 | — |
| Review notes | Two old subscriptions (yearly, monthly) were never released and are not used. | C34 | — |
| Review notes | HOW TO TEST THE UNLOCK | no claim | — |
| Review notes | 1. The first launch may show two welcome screens, then the unlock window. | C28 | — |
| Review notes | "Start with 3 free notes" or a swipe down closes it. | C28 | — |
| Review notes | 2. Write 3 notes, tapping New Note for each. | C21 | — |
| Review notes | 3. Tap New Note again: the note shows "Unlock Easy Notes…". | C29 | — |
| Review notes | 4. Tap it and buy with your sandbox account. | C22 | — |
| Review notes | The limit lifts at once. | C22 | — |
| Review notes | Restore Purchase is in the same window. | C22 | — |
| Review notes | The window also opens from ••• > Unlock Easy Notes… on the Folders screen. | C30 | — |
| Review notes | On Apple Watch, New Note after 3 notes says to unlock on the iPhone. | C31 | — |
| Review notes | OTHER NOTES | no claim | — |
| Review notes | iCloud sync is off until turned on in Settings. | C36 | — |
| Review notes | The remote notifications background mode is only for CloudKit's silent sync notices; the app never shows a notification. | C37 | — |
| Review notes | Import and Export use Apple's Files picker, so the app reads or saves only files the person picks. | C38 | — |
| Purchase display name: com.summercloude.plaintexteditor.unlock (en-US) | Unlock Easy Notes | C22 | — |
| Purchase description: com.summercloude.plaintexteditor.unlock (en-US) | As many notes and folders as you like | C22 | — |
| Purchase review notes: com.summercloude.plaintexteditor.unlock | Easy Notes is free with 3 notes and 2 folders. | C20, C21 | — |
| Purchase review notes: com.summercloude.plaintexteditor.unlock | This one-time purchase removes the limit on every device. | C22, C23 | — |
| Purchase review notes: com.summercloude.plaintexteditor.unlock | To find it: write 3 notes, then tap New Note; or ••• > Unlock Easy Notes… on the Folders screen (on a Mac, Easy Notes > Unlock Easy Notes…). | C29, C30 | — |
| Purchase review notes: com.summercloude.plaintexteditor.unlock | A fresh install's first launch may also show it after two welcome screens. | C28 | — |
| Purchase review notes: com.summercloude.plaintexteditor.unlock | People who bought Easy Notes 1.0 have no limit and don't see it; every sandbox copy, App Review's included, does. | C25, C32 | — |

## Rule questions
| Question (exact words sent) | Answer | Quote | Source | Read |
|---|---|---|---|---|
| What are the current length limits, in characters or bytes, for these App Store Connect fields: app name, subtitle, keywords, promotional text, description, What's New in This Version, App Review notes, in-app purchase display name, and in-app purchase description? Quote Apple's text for each limit. | confirmed (two Apple pages disagree on a purchase's name and description; the stricter, 30 and 45, is used) | "The name must be at least two characters and no more than 30 characters." … "You can provide up to 100 bytes of content." … "The description must be no more than 45 characters." | https://developer.apple.com/help/app-store-connect/reference/app-information/platform-version-information/ and the pages named in `submission_check.py` | 2026-11-18 |
| Under the App Review Guidelines and App Store Connect Help, may an app's description, promotional text or What's New in This Version state that the app is free to download, or that an in-app purchase removes a limit? Quote each passage that allows, requires or restricts price or purchase wording in those fields. | not found for "free to download"; confirmed that the description must say what needs a purchase (Q1, Q2) and that promotional text may carry sales news (Q3) | see Q1 to Q4 | https://developer.apple.com/app-store/review/guidelines/ | 2026-11-18 |
| In which App Store metadata fields do Apple's guidelines say prices or pricing information should not appear (for example the name, subtitle, keywords, screenshots or previews)? Quote the passage. | confirmed | "Metadata such as app names, subtitles, screenshots, and previews should not include prices, terms, or descriptions that are not specific to the metadata type." (2.3.7) | https://developer.apple.com/app-store/review/guidelines/ | 2026-11-18 |

## Screenshots
| File | SHA-256 | Captured by |
|---|---|---|
| `shots/one.png` | `b18c83daffba6679b27cbfe06a692365e6ff58079f9767a883ff1b45b10f5cea` | a command |

Whether the four new card 6 files were uploaded with 1.1 isn't recorded: Owner's picture of the version's screenshots.

## Overrides
| Item | Reason | Owner's words | Date |
|---|---|---|---|

## At release
- Release at once on approval: 1.0 is free with no limit until 1.1 is out, and anyone who gets it then counts as an
  earlier buyer.
- The website's limit and unlock lines, the security page, `llms.txt`: through summercloude_EasyNotes, each on Owner's yes.
- Run this check again once released: the drift check compares the live description and What's New with this record.
- 1.2's wording: say what's included and what needs the purchase without the word "free" where it isn't needed
  (Apple doesn't say "free to download" is allowed; rule question 2).
