# Each project runs on this Mac in one command, on local sample data only

Definition: [Each project runs on this Mac in one command, on local sample data only](README.md#each-project-runs-on-this-mac-in-one-command-on-local-sample-data-only).

Each product runs on this Mac in one command that uses only local data: no `--remote`, no remote bindings, no live
keys. The command is checked for that before any agent uses it, and the project's map says, above its table, how to
start it safely and what counts as proof (rules file, step 4; the note `feature-map.md`).

**State: live since 20 Nov 2026, not proved.** v6 switched on in every project that day (Owner: "All projects").
No project's command has been checked under it yet. Picture: none; it is a command.

## Sub-features

- **One command**, written above the map's table.
- **Local only**: no `--remote`, no remote bindings, no live keys.
- **Checked first**, before any agent uses it.

## How a user gets to it

- Agents run it before they use the product as a user would; Owner can run the same line.

## How to try it

- **In a project with a map**, run the command written above its table. Look for: the product starts with only
  sample data the test made; the command and its configuration name no `--remote`, no remote binding and no live
  key.

## Gotchas

- A project's `.claude/launch.json` may also hold a start command that reaches live services (for example
  `wrangler dev --remote`). Never use those for agent tests.
