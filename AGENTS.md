# Authoring and review rules

This file is the single source of truth for writing, changing and reviewing skills in this repo. After every edit, come back to these rules and check the change against them.

## What a skill is for

A skill earns its place by doing **better than an agent with web access to the Future AGI docs**. Add content only where the docs fall short:

1. **Corrections**: the docs or READMEs say one thing and the shipped code does another.
2. **Procedure**: the order of operations, the checkpoints, and the verification step a good engineer would follow.
3. **Judgment**: which option to pick and why (evaluator choice, optimizer choice, gateway versus Protect).
4. **Traps**: things that fail silently.

If an agent could get it from one docs page, link the page instead. Every line costs context in every session that loads the skill.

## Structure

- `skills/<name>/SKILL.md` holds the frontmatter plus the workflow. `name` equals the directory name, in lowercase-hyphen form, at most 64 characters. `description` is at most 260 characters, and all of them together at most 5,200 (`scripts/validate.py` enforces both): one sentence with what the skill does, one with the words users actually type. The first 60 characters matter most.
- **The name must work alone.** Claude Code gives its skill list 1% of the context window and serves its built-in skills first. On a 200K window with the newest models nothing is left, and every other skill is listed by name only, whatever its length. So a new skill's name says what the job is. Published names don't change.
- **"Another job?" line.** Each task skill has one line before the ground rules that names the neighbour to load for the jobs it is often confused with. This is where "not for" belongs, not in the description.
- After a change to a name, a description or that line, run `evals/run_triggers.py` with default settings on the rows of that skill and its neighbours.
- `skills/<name>/references/*.md` holds detail that's loaded only when needed. Each reference has `name` and `description` frontmatter.
- **Routing lives in exactly two places:** one line per reference in the `## Use case specific references` list in SKILL.md, and that reference's frontmatter `description`. Don't add "when to use" prose anywhere else.
- **Capability index:** every reference belongs to a capability in `capabilities.json`. After editing it, run `python3 scripts/capabilities.py`. CI fails on a gap or a stale `CAPABILITIES.md`.
- **Budgets:** SKILL.md has at most 260 lines and each reference at most 170 (`scripts/validate.py` enforces both). Aim well under. If you're near the limit, you're probably restating docs.
- **Self-contained installs:** skills are installed one at a time, so never link to another skill's files. Refer to other skills **by name** ("the `futureagi-evals` skill"). Shared content lives in `shared/` and is copied into every skill by `scripts/sync_shared.py`.

## Shared content

- `shared/ground-rules.md` is injected between the markers in every SKILL.md.
- `shared/platform.md` is copied to `references/platform.md` in every skill.
- Edit only the files in `shared/`, then run `python3 scripts/sync_shared.py`. CI fails if the copies drift.

## Code in skills

The docs are partly stale (retired packages, wrong class names, wrong headers), so the skills carry **minimal, verified snippets** for the critical paths. The rules:

- **Verify before committing.** Run the import, the signature check, or the offline call against the latest published package in a clean environment, and add or update the matching smoke test in `tests/`.
- Keep snippets to the few lines that matter (register, the instrument call, `evaluate()`, the base URL). Link to the docs for full examples.
- Never install a retired package (`ai-evaluation`, `agent-opt`, `agent-simulate`) in a code block. The validator rejects it.
- Pseudo-code is fine for logic that's specific to the user's app.

## Facts and versions

- Record versions when a claim depends on them ("as of 0.3.4"). When a package releases, re-run `tests/` and check the claims marked with versions.
- When docs and code disagree, follow the code, say that the docs differ, and file a docs issue at https://github.com/future-agi/docs/issues.
- MCP tool names and parameters come from the live server. Name only the tools a workflow actually uses, and tell the agent to read the schema.
- The validator rejects a tool name that isn't in `scripts/mcp_tool_names.json`. After a platform release, refresh the list with `python3 scripts/mcp_tool_names.py --refresh <platform checkout>`. Without arguments the script also lists the tools that only the new server has: give each one a fallback. A word that isn't a tool goes into `NOT_TOOLS` in that script, with the reason.

## Behavior every skill must keep

- Credentials are checked by name only and never printed or requested in chat.
- Anything that spends credits or changes shared state (runs, label moves, eval tasks, deletes, global config edits) needs explicit approval.
- Work ends with verification (fetch the trace, read the results, diff the rendered prompt) and a report with links.
- Use the cheapest valid method first: deterministic checks before judges, small runs before full runs.

## Versioning

Any change to skill behavior bumps the version in **all four** of `.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json`, `.codex-plugin/plugin.json` and `.cursor-plugin/plugin.json`, to the same value, with a `CHANGELOG.md` entry. Tooling-only and docs-only changes don't bump it.

## Reviewing a pull request

Judge each change on these points, in order. Correctness and the "beats the docs" test matter more than formatting nits.

1. **Correct against the shipped code?** Check every new import, signature, default, header and URL. Ask for the test that proves it.
2. **Beats the docs?** Flag anything an agent could get from one docs page. Prefer fixing the docs and linking to them.
3. **In the right place?** Is it a new reference, or should it extend an existing one? Is the routing in exactly the two places?
4. **Concise?** Flag filler, restatements and self-evident steps. "This line means nothing to the reader" is never a nit.
5. **Safe?** Secrets handling, approval before spend or shared-state changes, no destructive defaults.
6. **Synced and versioned?** `scripts/validate.py` passes, `--online` passes, and the version is bumped if behavior changed.

If the diff is clean on all six, say so plainly.
