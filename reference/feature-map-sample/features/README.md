# Receipt Keeper — feature list (a made-up example)

The agents read and update this list. The pictures `Receipt Keeper Map.pdf` and `Receipt Keeper Map.png` (wide) and `Receipt Keeper Map (phone).png` (upright) are
drawn from this table by a script, so the list and the pictures never disagree.

Start it for testing: run the local copy with a throwaway data folder that the test makes itself; never use a copy the test did not start.
What counts as proof: a picture of the screen after each step, or the exact command with its output.

Competitors: A = Alpha Scan, B = Billfold, C = Cashbook

| Feature | Area | Who has it | Users expect it | Decision | Version | State | Last proved |
|---|---|---|---|---|---|---|---|
| [Scan a receipt](#scan-a-receipt) | Capture | us, A, B, C | yes | keep | 1.0 | live | 12 Nov |
| [Import from photos](#import-from-photos) | Capture | us, A | yes | keep | 1.0 | live | 12 Nov |
| [Read the total automatically](#read-the-total-automatically) | Capture | A, B, C | yes | copy | 1.1 | planned | |
| [Folders](#folders) | Organise | us, A, B | yes | keep | 1.0 | live | 10 Nov |
| [Tags](#tags) | Organise | B, C | some | copy | 1.2 | planned | |
| [Search by shop or amount](#search-by-shop-or-amount) | Find | us, A, B, C | yes | do better | 1.1 | building | |
| [Export to PDF](#export-to-pdf) | Share | A, B, C | yes | copy | 1.1 | planned | |
| [Monthly report](#monthly-report) | Share | C | no | do better | 1.2 | planned | |
| [Team sharing](#team-sharing) | Share | C | no | skip | none | skipped | |
| [Sign in with Apple](#sign-in-with-apple) | Account | us, A, B | yes | keep | 1.0 | live | |
| [Sync across devices](#sync-across-devices) | Account | A, B, C | yes | copy | later | idea | |

## What each feature is

### Scan a receipt
The user points the camera at a paper receipt and the app keeps a sharp, straightened picture of it, so the paper
can be thrown away. It includes finding the receipt's edges and cropping to them. It does not read the total or the
shop's name: that is "Read the total automatically".

### Import from photos
The user picks receipt pictures already in the Photos library, one or several at once, and the app keeps them just
like a scanned receipt. It does not watch the library for new pictures; the user always chooses.

### Read the total automatically
After a scan or an import, the app reads the shop's name, the date and the total from the picture and fills them in,
so the user rarely types. The user can correct any of them. It does not read each line item on the receipt.

### Folders
The user files each receipt in a folder they name, such as "Tax 2026" or "Home", and a receipt sits in one folder at
a time. It includes making, renaming and deleting folders. Labels that a receipt can carry several of are "Tags".

### Tags
The user adds short labels, such as "work" or "warranty", and one receipt can carry several. It includes filtering the
list by a tag. It does not replace folders: a receipt still sits in one folder.

### Search by shop or amount
The user types a shop's name or an amount and sees the matching receipts at once, so a receipt is found in seconds
when a return or a claim needs it. It searches what "Read the total automatically" filled in and what the user typed.
It does not search the text printed elsewhere on the receipt.

### Export to PDF
The user picks receipts and gets one PDF of their pictures and totals to send to an accountant or an employer. It
does not send the file itself: the user shares it with the phone's usual share sheet.

### Monthly report
At the end of each month the user sees what they spent, by folder and by shop, and can save it as a PDF. It covers
only the receipts kept in the app; it is not a budget and sets no limits.

### Team sharing
Several people would share one set of folders, such as a small business's staff. Skipped: the vision is one person
keeping their own receipts, and only one competitor offers it.

### Sign in with Apple
The user signs in with their Apple account, so their receipts belong to them and can later move to a new phone. It
includes signing out and deleting the account. Keeping receipts the same on several devices is "Sync across devices".

### Sync across devices
A receipt added on the phone would appear on the user's iPad and Mac too. An idea with no version yet: it needs a
server or iCloud, and Owner has not chosen when.
