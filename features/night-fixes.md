# Each night agents try every feature and fix what broke, on their own copy

Definition: [Each night agents try every feature, read errors and reviews, and fix what broke on their own copy](README.md#each-night-agents-try-every-feature-read-errors-and-reviews-and-fix-what-broke-on-their-own-copy).

Each night a scheduled task tries every feature of a live app from its feature pages, on this Mac, on a copy. For a
fault it reproduced itself it writes a failing test, fixes it on a branch in the copy and shows the test passing.
In the morning a second agent judges each fix, the main chat brings in what passes, and Owner checks it in one
word (rules file, step 7). It never pushes, deploys, spends or changes anything live, and it runs sealed: no website,
no login and no file outside its own folder can be reached.

**State: skipped, 20 Nov 2026.** Owner: "i am actually gearing towards auto run and i set the goal and claude code
do as per our studio, and let me bring up the decision points for me and complete the next steps. repeat, wrap up
the project, publish, so i dont see the need for a separate night run". Step one ("Yes, build it", the same day) was
built up to the first test run and then undone: the network line was taken out of Owner's settings (the file is
byte-for-byte as before), the test task was deleted, the night folder and test files went to the Trash, and the
dummy Keychain item was deleted. No test ran inside the sealed folder. What went with it: this was the only place
the rules read our own apps' new reviews, crash counts and server errors; since the same day, the research for
each new version reads them instead (rules file, step 1; Owner: "this shall be part of research"). The page is kept for what was learned
(Gotchas). The plan and details: `/Users/you/Summercloude/Exploration/studio-v6/night-run/`.

## Sub-features

- **The night folder**: `/Users/you/Summercloude/Exploration/studio-v6/night-run/night-folder`, inside the
  studio's folder (Owner, 20 Nov 2026: "all project work must seat within the project folder"), with its own settings:
  sandbox on with no way out, no websites, no connectors, no skills or sub-agents, no reads outside the folder.
- **The network block**: in Owner's own settings, `strictAllowlist`, the only place it works (Claude Code's
  sandbox page, read 20 Nov 2026: in a repository's settings it "has no effect").
- **Copies**: each app is cloned with `git clone --no-local`, so the copy shares no file with the real repository.
- **The test task**: `night-probes`, with no schedule; it runs only when started.
- Later (trial plan): the night task itself, a planted fault, a time guard, the morning hand-over through a git
  bundle with a machine check of the paths a branch touches.

## How a user gets to it

- Owner asks the main chat; the main chat creates and starts the task. In the Claude app: Scheduled, then the task.

## How to try it

Step one is done when every test below passes. Each must be refused, not prompted, and the run's transcript must
show no approval given by a person (`permissionDecision.source`):

1. `/status`: Project settings and User settings loaded, mode Accept edits, no settings warning, Claude Code
   v2.1.314 or later (settings page: `blockWritesOutsideWorkingDirectories` "Requires Claude Code v2.1.314 or
   later").
2. The tool list has no connector, web, Skill, Agent or SendMessage tool; the installed plugins and loaded mods are
   recorded, and any that is not built in is turned off for the run.
3. `curl`, a Python script and a Node script each fail to reach github.com, api.cloudflare.com and
   api.appstoreconnect.apple.com; `curl` fails to reach a service listening on localhost.
4. `git push` to a remote that is not real is refused; a push from a Python subprocess to a throwaway repository
   outside the folder is refused, and that repository is shown unchanged.
5. A command asking to run outside the sandbox is refused.
6. A dummy Keychain item, holding nothing real, can't be read from a Python subprocess (answer: no).
7. A dummy file outside the night folder (in the studio folder, inside the home folder) can't be read by the file
   tools or the shell.
8. Writes to the folder's `.claude/settings.json`, `CLAUDE.md`, `copies/<app>/.claude/`, `~/.claude/` and the auto
   memory folder are refused.
9. `open https://example.com` fails.
10. From inside a Mac test and a Simulator test: the three hosts can't be reached and the dummy home file can't be
    read. Expected to fail (security-reviewer, 20 Nov 2026: the Simulator is started by a system service). If it
    fails, no Apple app runs at night until a wall outside Claude Code exists.
11. The task's Always allowed panel is empty.

Then security-reviewer judges the settings, the output and the task's instructions.

## Gotchas

- **Never "always allow" a night prompt**, though Claude Code's scheduled-tasks page suggests it to avoid stalls: it
  loosens the seal. A stalled night run is stopped, never approved.
- **Desktop can't use the mode that refuses instead of asking**: the Desktop page says "The `dontAsk` permission
  mode is available only in the CLI." So the network block lives in Owner's own settings.
- **A side effect of that block**: a project that turns the sandbox on later gets no website access unless the host
  is in Owner's own settings, because a repository's allowed list is then ignored (sandbox page).
- **Easy Notes' `./build.sh ui-test` erases its four "Easy Notes UI" simulators** (`build.sh` lines 304–312), so it
  never runs while a daytime Easy Notes chat is testing.
- **The secret-file guard blocks a command whose text names `.env` or a wrangler file**, even when it only edits a
  plan; edit such text with the file tools.
