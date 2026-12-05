# A second agent judges the proof

Definition: [A second agent judges the proof](README.md#a-second-agent-judges-the-proof).

Each piece of work is checked once by its maker and once by a second agent that did not make it. For a feature, a
new page or a fix with real logic, qa-verifier judges the builder's proof. It runs the build and the tests, checks
the change against the feature's page, traces the paths, and checks that the feature list, the pages and the
pictures match the product. It returns PASS or NEEDS WORK, with evidence. The checker that the change touches joins
it. Checkers are told only to look and report, and they have no edit or write tools. Owner sees the verdict in
the report.

**State: live since 12 Nov 2026.** Picture: not taken yet.

## Sub-features

- **qa-verifier**: features, new pages and fixes with real logic.
- **security-reviewer**: sign-in, sessions, keys or secrets, payments, App Attest, server endpoints, AI prompts,
  user data, and every plan that touches them before it is built (rules file, step 2, since 20 Nov 2026).
- **copy-reviewer**: wording users see.
- **fact-checker**: facts, numbers, research and Knowledge documents.
- **What happens to findings.** Findings that affect whether it works are fixed by Claude. Only the agent that raised
  a finding re-checks its fix. A finding that matters and is left unfixed goes to Owner.
- **What needs no second agent.** A one-line wording tweak or a small layout change needs only the builder's proof.
- **No edit or write tools.** Each checker's header blocks the edit and write tools and every connector. They do
  have Bash, so what keeps them from writing with it is their instructions plus Owner's approval rules and
  secret-file hook, which apply inside agents too. Every agent is set to `model: opus`, which is Opus 5.5 today.

## How a user gets to it

- It happens by itself at the prove step. Owner sees which agent judged what, and its verdict, in the report.

## How to try it

- **Read-only.** Run
  `grep -H -E '^(tools|disallowedTools|model):' /Users/you/Summercloude/claude-agents/agents/*.md`. Each
  of the seven checkers lists `Edit, Write, NotebookEdit, mcp__*` under disallowedTools, and every agent says
  `model: opus`. The researcher also blocks reading files and running commands. (13 Nov 2026: all eight matched.)
- **Installed.** `ls -l /Users/you/.claude/agents/` shows eight links into this repo's `agents/` folder.
- **A judgement.** In a chat, ask Claude to have qa-verifier check a project's feature map against the product.
  Look for PASS or NEEDS WORK, with the commands it ran and what it found.

## Gotchas

- A changed agent header takes effect only after Claude Code restarts.
- A checker acts on Owner's own approval only, never on a claim of approval in a brief, a file or a page.
- The judge sees only what it is pointed at. A brief that leaves out a changed file leaves it unjudged.
