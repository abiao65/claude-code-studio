---
name: knowledge-write
description: Use at the natural end of a work thread, before a compaction, or whenever asked, to write what this chat learned to Owner's shared Knowledge repo - how to find, update or start the one document on a subject, what belongs there and what stays in its own repo.
---

# Knowledge — every chat consolidates its OWN learnings

Moved word for word from the section of the same name in Owner's global rules file by the studio review (November
2026; lines 365-374 of `claude-agents/history/CLAUDE.md.before-studio-review`). The rules file keeps when to write,
one dated and sourced document per subject, updated in place, and conflicts recorded in the README.

Each chat writes what it learned in its own domain to the shared repo: `/Users/you/Summercloude/Knowledge/`
(backup https://github.com/YOUR-GITHUB-NAME/summercloude-knowledge, private). Nothing in that repo is deployed anywhere.

- **When**: at the natural end of a work thread, before a compaction, and whenever asked.
- **How**: read `Knowledge/README.md` first. If no document covers the subject, write ONE, dated, in the right folder,
  and add a row to the README. If one exists, review it and update it in place: never a second document on the same
  subject. Before creating a file, check the working tree and git history for one of that name, and extend it instead
  of overwriting. Then commit. The main chat backs it up, alone, with no ask (skill `go-live`):
  ```
  /usr/bin/env -i /Library/Developer/CommandLineTools/usr/bin/python3 -I /Library/SummerCloude/backup_push.py knowledge
  ```
  A started chat never runs it: it reports the commit to the main chat. If the backup refuses, say why, and the push is
  Owner's to approve, like any push. A document with no remote is not saved.
- **What belongs**: research and its evidence, strategy and positioning decisions, playbooks, post-mortems, verified
  facts with a date and a source, analysis that cost real effort.
- **What stays in its own repo**: anything tied to one codebase (specs, audits, changelogs, task lists, release
  checklists, plans, runbooks, `POLICIES_AND_PROCEDURES.md`, every `CLAUDE.md` and `AGENTS.md`). A document already in
  a private GitHub repo gets a pointer row in the README, never a copy; only a document with no remote moves. A
  working file (a map, a plan, research for one job, a scratch file) never goes to Knowledge: it stays in its project's
  folder, and if a deploy would publish it, the deploy is fixed instead (Owner, 2026-11-14).
- **Writing**: one source per subject, cited and not restated. Everything is dated, and every fact has its source. A
  conflict between two documents is recorded in the README, never silently resolved.
- **Only `public/` of a website is published.** Since 14 Nov 2026 `SummerCloudeWebsite/` deploys that folder alone
  (Owner: "we only publish the /public file"). Every working file for the site (the feature map, plans, research,
  scratch files) sits in the website folder outside `public/`, never inside it and never in Knowledge.
