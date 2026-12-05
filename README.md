# Studio: one person's Claude Code setup for building apps with agents

This is the setup I use to build iOS and Mac apps and websites with Claude Code. I give the goal, who it is for and why.
Claude and eight agents research, map, plan, build and prove the work, and they come back to me only for the calls that
are mine: the feature map, prices, scope, and each push, deploy, spend or App Store submission.

I'm sharing it so you can copy it, not just read about it. Everything here is the setup I use today (studio v6), with
my home folder, Apple team ID and private notes taken out. In the files I'm called **Owner**, so the rules read as if
written for whoever installs them. I update this repository with each new version of the studio.

**Start here, with nothing to install:** look at the sample feature map for a made-up app,
[`reference/feature-map-sample/features/README.md`](reference/feature-map-sample/features/README.md), and its picture
beside it. Every job in the studio starts from a map like this one.

## How a job runs

The whole method is one rules file, [`CLAUDE.md`](CLAUDE.md), under 200 lines. Every job follows the same steps:

1. **Brief and research.** I give the goal, who it is for and why. Before a new app, site or big feature, a sealed
   researcher (web only, no files) reads competitors' features, their pricing and every review it can reach.
2. **Map, screens and plan.** Every product has a feature map: a list for the agents, a picture for me. The map, with
   its drawn screens, is the one thing I approve before a build. The plan is Claude's, and a second agent attacks it
   first.
3. **Build.** Feature by feature, without stopping to ask, with a commit after each proved part.
4. **Prove.** "It builds" is not proof. Agents use the product like a user, in a Simulator or a local copy, on sample
   data only, and a second agent judges the proof.
5. **My part.** One short report by feature, with a list of only what needs my hands or judgement.
6. **Go live.** Each push, deploy, spend and submission waits for my OK, one action at a time.
7. **Learn.** A mistake that happens twice becomes a check a machine runs (a test or a hook), proposed to me, rather
   than another written rule.

Four hard rules sit above all the steps: security first; no spending without my OK; nothing reaches me unverified
(every proposal rests on research done for it); and nothing I decided changes without my yes.

## What's inside

| Path | What it is |
|---|---|
| `CLAUDE.md` | The rules file: goes in `~/.claude/CLAUDE.md`. |
| `agents/` | The eight agents: researcher, plan-critic, cost-guard, qa-verifier, security-reviewer, copy-reviewer, fact-checker, app-review-specialist. The seven checkers only read and report. |
| `skills/` | Procedures that load when their step starts: research, map review, prove, go live, monthly check, started chats, writing what was learned. |
| `rules/` | Notes that load when the work needs them: feature maps, app security, Apple and Worker operations, UI standards, App Store copy and submission, rating prompts, other languages. |
| `hooks/`, `settings.example.json` | The secret-file hook, and an example of my settings: permission rules, auto mode and how every hook is wired. |
| `tools/studio_guard.py` | Runs before every shell command. Pushes, deploys, uploads, publishes and calls to the paid API hosts it knows wait for my answer at a prompt, and a commit holding a secret is refused. It cannot see inside scripts it is not shown. |
| `tools/folder_guard.py` | Asks before a new project folder in `~/Summercloude`, and refuses any other new file loose there or in the home folder. It sees the paths a command names, not paths built inside scripts or loops. |
| `tools/verify_check.py` | At the end of each reply, sends Claude back once when a recommendation names no source. It checks that a source is named, not that the source is right. |
| `tools/old_rules_notice.py`, `tools/config_change_log.py` | Two more hooks: one tells a chat started before the rules changed to start afresh, the other logs when settings change during a chat. |
| `tools/feature_map_view.py` | Draws a feature list as two pictures (wide, and upright for a phone). |
| `tools/plain_check.py`, `tools/msg_audit.py` | The plain-English check for pages the owner approves, and a counter for long or repeated messages. |
| `tools/submission_check.py` | Checks an App Store submission record against the live price, the app's pages and Apple's limits before anything is pasted or sent. |
| `tools/store-send/` | Source for reference only in this release: its installer needs a list of your own apps (`app-ids.txt`, not included), and its installer test assumes my six apps. The source of a small tool that sends a checked submission to App Store Connect with an individual API key and a fixed list of allowed writes. Its installer builds it and signs it (ad hoc) on your Mac. I still click Submit. |
| `features/` | The studio's own feature map, with a page for each main feature and the pictures drawn from it. |
| `reference/` | A made-up sample feature map, the submission process and its templates, and the Protect checklist. |

Some pages point to my private working notes and knowledge files (under `Summercloude/Exploration/` and
`Summercloude/Knowledge/`, and two pattern notes in `~/.claude/`). They are not included, and you don't need them:
an agent that finds a file missing works from the rules here. The Knowledge repository is optional. It is where my
chats write what they learn (skill `knowledge-write`); start your own folder at `~/Summercloude/Knowledge/` if you
want the same habit, or tell Claude to skip that step.

## Install on a Mac

I run it on Claude Code 2.1.334 (the desktop app, 5 Dec 2026); some agent settings need a recent version. You need
Claude Code and Apple's Command Line Tools, which provide `/usr/bin/python3`, git and the Swift compiler the
tools use:

```bash
xcode-select --install
```

The tools expect this repository at `~/Summercloude/claude-agents`, the folder the studio grew up in.

```bash
git clone https://github.com/abiao65/claude-code-studio.git ~/Summercloude/claude-agents
```

```bash
/usr/bin/python3 -I ~/Summercloude/claude-agents/tools/set_paths.py
```

That swaps the placeholder `/Users/you` for your own home folder in every file. Do it before copying anything. Then:

1. Read `CLAUDE.md` first. It is written for one owner, and you will want to change the names, rules and limits to
   your own. If you build for Apple, replace the placeholder team ID `TEAMID0000` with your paid team's ID in both
   places it appears: `CLAUDE.md` and `rules/apple-and-worker-operations.md`. Then copy `CLAUDE.md` to
   `~/.claude/CLAUDE.md` (merge it by hand if you already have one).
2. Link the agents and copy the notes, skills and hooks:

   ```bash
   mkdir -p ~/.claude/agents ~/.claude/rules ~/.claude/skills ~/.claude/hooks
   ```

   ```bash
   ln -s ~/Summercloude/claude-agents/agents/*.md ~/.claude/agents/
   ```

   ```bash
   cp -R ~/Summercloude/claude-agents/rules/ ~/.claude/rules/ && cp -R ~/Summercloude/claude-agents/skills/ ~/.claude/skills/
   ```

   ```bash
   cp ~/Summercloude/claude-agents/hooks/* ~/.claude/hooks/ && chmod +x ~/.claude/hooks/block-secret-files.sh
   ```

3. Merge `settings.example.json` into `~/.claude/settings.json`. It is my working settings, minus my own allow rules
   and private connectors: deny rules that keep Claude's tools off secret files, ask rules that make pushes, deploys,
   App Store uploads, secrets and remote data changes wait for you, bypass mode switched off, auto mode's `hard_deny`,
   and the hooks. Add ask rules for any other tool of yours that publishes, sends or spends.
4. Restart Claude Code, check that the eight agents are listed, and check that a risky command really waits for you.
   In a new chat, ask Claude to run this harmless push (the folder has no remote, so nothing can leave your Mac). You
   should see an approval prompt before it runs; refuse it.

   ```bash
   mkdir -p /tmp/studio-check && cd /tmp/studio-check && git init -q && git push origin main
   ```

5. Run the tests:

   ```bash
   for t in test_studio_guard test_folder_guard test_old_rules_notice test_backup_push verify_check_test; do /usr/bin/python3 -I ~/Summercloude/claude-agents/tools/$t.py || echo "FAILED: $t"; done
   ```

   ```bash
   /usr/bin/python3 -I ~/Summercloude/claude-agents/tools/submission_check.py --self-test
   ```

`tools/store-send/` is included as source for reference. Its installer needs your own app list and runs with your Mac
password, so read `tools/store-send/install.sh` in full before adapting it.

The guards protect against an agent's mistakes, not against a determined attacker on your Mac. Read what each one
does before you rely on it.

## Credits

The studio's ideas come from people who published theirs, and it keeps weighing new ones against what they share.
Thank you:

- **Lauren Tan**, for [pstack](https://github.com/cursor/plugins/tree/main/pstack) (MIT licence) and her conversation
  with Roman Ugarte on YC's Lightcone episode
  ["The Rise Of AI Coworkers"](https://www.youtube.com/watch?v=y1-9yeYLJUo) (14 Nov 2026): the feature map as the
  backbone of a product, agents that run the app like a user, review agents, and turning a mistake into a check (a
  mistake class "counts once it has happened twice"). Her published feature map example is in `reference/feature-map-example/`,
  with its licence.
- **Garry Tan**, on the same episode (from the transcript I worked from): learning which steps the owner always
  approves, and regularly pulling in what other builders publish, which became the studio's monthly read. His
  [gstack](https://github.com/garrytan/gstack) is among the setups that read checks.
- [A post by @0xcloudvex](https://x.com/0xcloudvex/status/2119467914663227721) (8 Nov 2026) about Lauren Tan's agent
  workshop, which shaped the studio's working principles in version 5.
- Anthropic's [How we built Claude Code auto mode](https://www.anthropic.com/research/claude-code-auto-mode),
  [Building a C compiler with parallel Claudes](https://www.anthropic.com/research/building-c-compiler) and
  [Disrupting an AI-orchestrated cyber espionage campaign](https://www.anthropic.com/news/disrupting-AI-espionage).
- The [OWASP Top 10 for LLM Applications 2026](https://github.com/GenAI-Security-Project/GenAI-LLM-Top10/blob/main/2026/README.md),
  for the Protect checklist.

Being weighed for the next version, not adopted yet:

- **Addy Osmani**, two posts on X: [on code review](https://x.com/addyosmani/status/2114604912520921136) and
  ["Your Ambition is your Agent's Bottleneck"](https://x.com/addyosmani/status/2128026328871952420).
- From the first monthly read of builders' public setups (November 2026): Every's compound-engineering plugin
  ([each lesson in its cheapest lasting form](https://github.com/EveryInc/compound-engineering-plugin/pull/1979),
  [before-and-after screenshots](https://github.com/EveryInc/compound-engineering-plugin/pull/1964)),
  [mattpocock/skills](https://github.com/mattpocock/skills/pull/1209) (prove a deliberate break landed before trusting
  a red test), and [twostraws/SwiftUI-Agent-Skill](https://github.com/twostraws/SwiftUI-Agent-Skill/blob/main/swiftui-pro/references/resizability.md)
  (a layout checklist for folding iPhones).

## Licence

MIT (see [LICENSE](LICENSE)), except `reference/feature-map-example/`, which keeps Lauren Tan's own MIT licence
beside it.
