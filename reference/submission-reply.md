# Reply to App Review: <App> <version>, <YYYY-MM-DD>

Template: after a rejection, any reply is drafted in a copy of this file beside the record,
`Store/submissions/<version>/reply-<YYYY-MM-DD>.md`, and checked with
`/usr/bin/python3 -I /Users/you/Summercloude/claude-agents/tools/submission_check.py --reply <that file>`.
It reaches Owner only in the box the check prints on a pass; a reply anywhere else has not been checked. The process:
`claude-agents/reference/submission-process.md`, part D.

The reply gives only the facts Apple asked for. It never asks for an exception, promises a later change, or asks
Apple to say what it will accept. Never put a password, key, token, phone number or demo account's address here.

## Header
- Public addresses: <only an email address published on the app's own pages, if the reply names one>

## Apple's message
<the guideline Apple cites, in Apple's words, from Owner's picture; leave out the submission ID>

## Reply
```text
<the reply exactly as it will be pasted>
```

## App Review check
The App Review checker reads Apple's message, the live listing and this reply first. Its VERDICT line goes in a new
row at the bottom (READY, NOT READY or READY WITH RISKS; never its route line, such as REPLY); the check reads only
the bottom row. `--fingerprint --reply <this file>` prints the row. A reply changed later needs a new read and a new
row.

| Verdict | Date | Fingerprint | Report |
|---|---|---|---|

## Overrides
| Item | Reason | Owner's words | Date |
|---|---|---|---|
