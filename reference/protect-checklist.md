# The Protect checklist

Part of studio v6 (installed 20 Nov 2026). security-reviewer checks every product against it.
Approved by Owner on 19 Nov 2026: all ten areas "Cover", no changes (review page
(a private review page)).
It is built from the standard security, fraud and abuse lists
(OWASP, Apple, Singapore PDPC, EU, Stripe, Cloudflare), checked 18 Nov 2026. The research and its sources:
`/Users/you/Summercloude/Exploration/studio-v6/protect-research.md`.

## How a product uses it

- Every threat below that applies to the product is named by at least one row in its map's Protect area. The row
  is the measure ("A spend limit per account on our AI server"), and it says which threats it stops.
- A threat that does not apply goes in one line under the map's table, `Protect, not applicable:`, with the reason
  ("SMS pumping: no SMS sign-in"). A reason that stops being true (SMS sign-in is added) makes the threat apply again.
- A threat that is neither covered nor ruled out is a gap. security-reviewer reports gaps in its whole-product check,
  before each release and each month for a live product.
- Likely and cost are for a small studio with consumer apps, a Cloudflare Workers server and a paid AI model: H high,
  M medium, L low. They are the researcher's judgement, not a measurement (Owner kept them as such on 20 Nov 2026), and set the
  order of work, not whether a threat is covered.

## The ten areas

Each threat is followed by its likely / cost rating.

### 1. Sign-in and accounts
Stop break-ins to accounts, and fake accounts made to farm free AI use.
- Trying leaked passwords at scale (credential stuffing): H / M
- Password guessing: H / M
- Stolen sessions or tokens, often by stealer malware: M / M
- Bulk fake or duplicate accounts to farm free AI, trials or referrals: H / H
- SMS pumping, where we pay per text and attackers profit (only with SMS sign-in): M / H
- Sign-in or tokens checked only on the device, not the server: M / H

### 2. Access, secrets and our own code
Stop one user seeing another's data, and keep keys out of what we ship.
- Changing an ID in a request to read another user's data: M / H
- Too much data returned, or fields writable that should not be: M / M
- Admin functions reachable by ordinary users: L / H
- AI or Stripe secret key shipped in the app or website code: M / H
- Misconfiguration (debug routes, loose access rules, public storage): M / H
- Forgotten old routes and test servers: M / M
- Injection (SQL, scripts, commands): M / H
- Our server tricked into fetching internal addresses, for example by an AI "read this link" feature: M / H
- Weak storage or encryption on the device: L / M
- Safety checks that switch off when something fails: M / M

### 3. Paid AI and the cloud bill
Stop anyone running up our AI or cloud bill: limits per user by cost, and hard caps on spend.
- Flooding our AI server to run up the model bill: H / H
- Our AI server used as a free route to the AI model, or resold: H / H
- Huge prompts, long answers, AI loops: M / H
- Abuse of paid side services (SMS, email, image generation): M / H
- Floods against our servers, billed by use (Cloudflare's limits are not a hard cap): L / M

### 4. AI features misused
Stop our AI being tricked into harm or leaks, and ask before sending personal data to an AI.
- Prompt injection or jailbreak, giving harmful answers under our name: H / M
- Hidden instructions in pages or files the AI reads: M / H
- AI leaking other users' or private data: M / H
- Our instructions to the AI extracted, with any secrets in them: H / L
- AI output shown or run unsafely (links, HTML, code): M / H
- AI given tools that act (send, delete, buy): L / H
- Wrong answers that users act on: M / M
- Personal data sent to a third-party AI without disclosure and permission (Apple rejects this): H / H

### 5. Payments, subscriptions and promotions
Stop card testing, refund abuse, and trial, promo and referral abuse.
- Card testing on a website checkout or "save card" form: H / M
- Purchases with stolen cards: M / M
- Buyers disputing real purchases (chargebacks): M / M
- Refund abuse, including App Store refunds of AI credits already used: M / M
- Trial, promo, referral and coupon abuse, and guessing codes: H / M
- Paid features unlocked without paying: M / M

### 6. Bots, spam, scraping and reviews
Stop bots, spam and scraping, and never manipulate reviews ourselves.
- Scraping our content or data: M / L
- Spam in user content, including AI-made spam (Apple requires report and block): M / M
- Bots getting past CAPTCHAs: M / L
- Fake clicks or votes: L / L
- Fake reviews, by us (banned) or against us: L / H
- Automated probing and scanning, now done with AI: H / L

### 7. Packages we use and our own accounts
Keep the packages we use, and our own Mac and accounts, from being the way in.
- A compromised package in our website or server build: M / H
- A third-party app SDK leaking data or carrying bugs: M / M
- Malware on our Mac using AI tools to hunt for secrets: M / H
- Leaked developer tokens (GitHub, Cloudflare, App Store Connect, AI provider): M / H
- Trusting other services' replies or unsigned webhooks: M / M

### 8. The user's own device
Protect app data on users' devices from stealers, screen capture and tampered apps.
- Mac stealer malware taking keychain, browser sessions and app data: M / M
- AI agents or screen recording capturing app content: M / M
- Malware driving local AI tools to search files: M / M
- Tampered apps or jailbroken devices calling our servers: L / M
- Tokens kept in plain files instead of the Keychain: M / M

### 9. Privacy and legal duties
Meet Apple's, Singapore's and the EU's privacy rules: consent, deletion, breach notice.
- Privacy policy link, and consent before collecting (always applies): H / H
- Collect only what each feature needs (always applies): H / M
- Account deletion in the app, reaching Sign in with Apple and the AI provider: H / H
- Breach notice (Singapore 3 calendar days, EU 72 hours; see "The facts behind it"), and telling the people affected: L / H
- Rules on sending data overseas and keeping it: H / M
- An EU representative when we have EU users: M / M

### 10. Noticing and responding
Get alerted fast, and have a plan ready: kill switch, key rotation, breach clock.
- No alerts on attacks or costs (the default today): H / H
- Alerts arriving too late, or only as an email that pauses nothing (a Cloudflare budget alert is one email): H / M
- No plan: kill switch, key rotation, breach clock: M / H

## Easy to overlook (the researcher's list; no source measures how often)

1. Hard caps on both bills (cloud and AI), and limits by cost per user, not only by number of requests
2. Fake accounts farming free AI use, and limits per device
3. SMS pumping on phone-number sign-in
4. Card testing on a website's "save card" form
5. Answering App Store refund requests for AI credits already used
6. Asking permission before sending personal data to a third-party AI (Apple 5.1.2)
7. Account deletion that reaches third parties too (Sign in with Apple, the AI provider)
8. Breach clocks: Singapore 3 calendar days, EU 72 hours
9. Our own Mac and package hygiene: rotate tokens, pin packages
10. Secrets placed in AI system prompts
11. Mac app data exposed to stealers and screen capture

## The facts behind it

Checked by fact-checker against each rule's own official page on 19 Nov 2026. These are legal summaries, not legal
advice: a case on the edge of a rule goes to a lawyer. Re-check a line before relying on it.

- **Singapore breach notice.** Assess a suspected breach quickly (the PDPC says generally within 30 calendar days).
  It must be reported if it is likely to cause significant harm or affects 500 or more people. Tell the PDPC as soon
  as practicable, and no later than 3 calendar days after deciding it must be reported. Tell the people affected if
  it is likely to cause them significant harm, unless an exception applies (for example, the data was encrypted).
  Source: https://www.pdpc.gov.sg/organisations/e-services/report-your-organisations-data-breach
- **EU breach notice.** Tell the supervisory authority without undue delay, and where feasible within 72 hours of
  becoming aware. This is not needed if the breach is unlikely to put people at risk. A later notice gives the
  reasons for the delay. Tell the people affected when the risk to them is high, unless an exception applies (for example,
  encryption). A business outside the EU tells the authority of every EU country where affected people live. A
  pending EU proposal, the Digital Omnibus (COM(2025) 837), would extend the deadline to 96 hours and focus on
  higher-risk breaches (European Parliament's Legislative Observatory summary: "extending the authority notification
  deadline to 96 hours"). As of 19 Nov 2026 it is not adopted: the Council agreed its position on 21 Oct 2026 and
  Parliament has not, so the 72 hours still applies. Sources: EDPB Guidelines 9/2022,
  https://www.edpb.europa.eu/system/files/2023-04/edpb_guidelines_202209_personal_data_breach_notification_v2.0_en.pdf;
  https://oeil.europarl.europa.eu/oeil/en/document-summary?id=1866785 ; Parliament's Legislative Train page, status
  "Tabled" (updated 25 Oct 2026).
- **Singapore overseas transfer and keeping data.** The PDPA limits sending personal data overseas and keeping it
  longer than needed. Source: https://www.pdpc.gov.sg/data-protection-obligations
- **EU representative.** This applies to a business outside the EU that offers goods or services to people in the EU,
  or monitors their behaviour there. It must name a representative in the EU in writing. The exemption needs processing that is
  occasional, has no large-scale sensitive or criminal-record data, and is unlikely to put people at risk, all three
  together; an app with steady EU users rarely qualifies. Source: EDPB Guidelines 3/2018,
  https://edpb.europa.eu/sites/default/files/files/file1/edpb_guidelines_3_2018_territorial_scope_after_public_consultation_en_1.pdf
- **Apple account deletion.** An app that lets people create an account must let them delete it, starting inside the
  app (5.1.1(v)). Apple says apps with Sign in with Apple should revoke the user's tokens through its REST API; the
  studio makes this a must. Sources: https://developer.apple.com/app-store/review/guidelines/ and
  https://developer.apple.com/help/app-review/guideline-reference/5-1-1-account-deletion
- **Apple and third-party AI.** The app must clearly disclose, and get explicit permission, before sharing personal
  data with third parties, "including with third-party AI" (5.1.2(i)). Every app needs a privacy policy link in App
  Store Connect and inside the app (5.1.1(i)). It needs consent before collecting user or usage data, even anonymous
  data, with an easy way to withdraw it (5.1.1(ii)). Source: https://developer.apple.com/app-store/review/guidelines/
- **Cloudflare spend.** A budget alert sends one email when the period's usage-based spend crosses a dollar amount,
  and pauses nothing; the docs give no alert frequency. Spending limits block only Workers and Durable Objects, each
  separately, and not instantly: "a limit does not guarantee a maximum invoice amount". AI Gateway has its own spend
  limits for AI requests sent through it. Sources: https://developers.cloudflare.com/billing/manage/spend-management/
  and https://developers.cloudflare.com/billing/manage/budget-alerts/
