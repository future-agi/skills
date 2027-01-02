---
name: futureagi-coding-agent-audit
description: Make your own coding agent (Claude Code, Codex, Cursor) work better and cost less, measured from its sessions. Use when it burns tokens, hits limits, repeats mistakes or ignores CLAUDE.md or AGENTS.md, or to find unused or harmful skills and MCP servers.
---

# Coding agent audit

You measure what a coding agent did in real sessions, change one thing in its rules or setup, and measure again. The result is a short list of changes, each with a number before and a number after.

**Another job?** Load that skill instead, if it is installed - only sending a coding agent's sessions to Future AGI: `futureagi-tracing`; an agent the user built: `futureagi-investigate`; an MCP server the user built: `futureagi-mcp-testing`.

<!-- BEGIN shared/ground-rules.md (edit there, then run scripts/sync_shared.py) -->
## Ground rules

- **Installed code beats this skill, and this skill beats stale docs.** Before writing code against a Future AGI SDK, confirm the names against the installed package (import it, read `help()`), or fetch the current docs page. `references/platform.md` explains how.
- **Retired packages.** `ai-evaluation`, `agent-opt` and `agent-simulate` are retired. Install `agent-learning-kit` instead; it keeps the same `fi.evals`, `fi.opt` and `fi.simulate` imports. Many docs pages still show the old `pip install` lines, so translate them rather than copying them.
- **One `fi` distribution per environment.** `futureagi` (prompts, datasets, knowledge bases, annotation queues) and `agent-learning-kit` (evals, Protect, simulate, optimize) both install into the `fi` package. Up to `agent-learning-kit` 0.3.8 they overwrite each other's files, so one of them breaks; from 0.3.9 on they share none. Keep them in separate environments (for example the app and the eval/CI job), or use the MCP server or REST API for the other side.
- **Secrets stay out of the transcript.** Credentials are `FI_API_KEY` and `FI_SECRET_KEY`, and `FI_BASE_URL` is needed only for self-hosted instances. Check whether a key is set by name (`[ -n "$FI_API_KEY" ]`, or grep env files for the variable name). Never print a value, read one back, or ask the user to paste one into chat.
- **Data access order.** Use the Future AGI MCP tools when they're connected (call `whoami` first to confirm the org and workspace). Fall back to the SDK, then to the REST API.
- **Spend and shared state need a yes.** Get explicit approval before anything that uses model credits or changes what teammates see: running evals, prompts, simulations or optimizations; turning on continuous eval tasks; creating, updating or deleting shared objects.
- **Evidence over anecdote.** Count before concluding, state the time window, and link every object you create or cite.
<!-- END shared/ground-rules.md -->

## Use case specific references

- what leaves the machine, connecting each agent to Future AGI, and the ways its traces go missing without an error: [references/connect-and-privacy.md](references/connect-and-privacy.md)
- tested SQL for `run_sql` on coding agent traces: arrival, failures, loops, heavy sessions, before and after: [references/platform-queries.md](references/platform-queries.md)
- which change fits which finding, the exact setting per agent, writing a rule that works, and a fair before and after test: [references/changes.md](references/changes.md)
- credentials, MCP/SDK/REST access, packages, docs access: [references/platform.md](references/platform.md)

## Do only what was asked

| Request | Steps |
| --- | --- |
| "Why so many tokens?", "what goes wrong?", "improve our AGENTS.md" | all, in order |
| "Which skills or MCP servers can go?" | 1, 3 with `--all-projects` (ask first), 4, 6. One that is unused here can be in daily use in another repository |
| "Did that rule help?", "does this skill do harm?" | 1, then 7 with the date of the change |
| "How is the team doing?" | 1, 2, then traces, or one `--json` file from each person |

## Workflow

### 1. Privacy first

Session files hold source code, prompts, command output and sometimes secrets. Tell the user the first two points:

- **The local audit opens no connection.** [scripts/session_audit.py](scripts/session_audit.py) prints names and counts, so that is all you see. Do not `cat` or `grep` session files, `~/.claude.json` or `config.toml` instead: that puts their text and tokens into your context, and so at your model provider.
- **Tracing sends content unless you stop it.** `@traceai/agents` captures prompts, replies and tool input and output **by default**. Always set it up with `--no-capture-content`, unless the user chose content after you explained it. Add `--scope project` when only this repository may be traced.
- Stay in the current repository. Use `--all-projects` only when the user agrees.
- Report by repository and by kind of failure. Do not rank people.

### 2. Choose the source

| Question | Source |
| --- | --- |
| Claude Code or Codex on this machine; which skill or MCP server; anything before tracing was on | the script |
| Cursor, Gemini CLI, many machines, older than 30 days, a trend or an alert | Future AGI traces |

Traces are not a full copy. The Claude Code exporter reports every MCP tool as `mcp_other`, gives no skill names when content is off, never sends history from before setup, and loses its longest prompts. Platform v1.68.3 also refuses the model and tool spans, and the exporter still reports no issue. So prove that traces are complete before you use a number from them, and use the script for skills and MCP servers even then. For a team without good traces, each person can run the script with `--json` and share that file: it holds names and counts only.

### 3. Count

From the repository to audit (Python 3.9+, no packages). Git worktrees of the same repository are included:

```bash
python3 <this skill's folder>/scripts/session_audit.py --days 30
python3 <this skill's folder>/scripts/session_audit.py --days 30 --json > ~/coding-agent-audit-before.json
```

Keep that JSON file. Claude Code deletes its session files after 30 days (`cleanupPeriodDays`), so without it there may be no "before" left when you want to compare. If the script stops because there is too much data, take a shorter window; do not raise `--max-gb` without a word to the user.

In Future AGI: call `whoami`, then `list_projects` and look for the coding agent project (`coding-agents` in the docs' setup command). Run the arrival query in [references/platform-queries.md](references/platform-queries.md) first, then the others with `run_sql`, **one at a time**. If a tool is not in your list, find it with `search_tools`. If there is no such project and the user needs one, follow [references/connect-and-privacy.md](references/connect-and-privacy.md).

Claude Code has its own reports, which the user types. `/usage` shows what counts against the plan, by skill and MCP server, for the last 24 hours or 7 days. `/doctor prompt-audit` finds old and conflicting instructions. `/insights` also reads sessions, but it sends their text to the model, costs tokens, and gives no number that you can compare later. Ask for `/usage` when the question is about a plan limit.

### 4. Read the numbers in this order

| Number | What it tells you |
| --- | --- |
| "Claude Code does not read AGENTS.md here" (last line) | Fix this first. The rules that the agent "ignores" were never loaded |
| Kinds of failure: `blocked by permissions`, `blocked by a hook` | Often the largest ones, above all in runs without a person. The agent tries another way each time. The cause is a setting or hook, not a rule |
| Failures by `sessions` | 3 or more sessions: a rule, script or setting is missing. One session: an accident, leave it |
| `same_failed_call_again` | The agent repeats a call that cannot work. Often the error message does not say what to do |
| `usd` by session, `subagent_share_pct` | Where the money goes. `usd` is the API list price per model, so it can be compared between models; token sums cannot. If there is a line "Not in the numbers below", add it: helper calls cost money too |
| `start_context` | Tokens in the first request, before any work: system prompt, rule files, skill list, tools. Every later step reads them again |
| `peak_context` far above `start_context` | Long sessions with several tasks, or a few very large results. See "largest results" |
| `cache_write` against `cache_read` | Many writes mean the cache breaks: long pauses, or a model or MCP server changed in mid-session. `/usage` in Claude Code counts the misses |
| `failed_pct_after` a skill, against the figure with no skill | Higher in 10 or more sessions: suspect the skill. It is a hint, not a cause: hard tasks load skills too |
| `usd` of a skill | What Claude Code itself books on the skill, mostly the work done under it. High is only bad when the work is not worth it. Always 0 for Codex |
| Skills never loaded; `by_user` equals `loads` | The model never chooses it. Fix its description, or remove it |
| MCP servers never called | Remove them for safety and faster starts. In Claude Code they cost few tokens, because tool definitions load only on demand |
| Longest total time, p95 against p50 | Slow tools. A wait for the user's approval can be inside the time |

If you count by yourself: Claude Code writes the usage of one request on several lines, so a plain sum is far too high. Cache reads cost 0.025 to 0.1 of the input price, depending on the model. The platform's `cost` column prices them at the full rate.

### 5. Find the cause

Take the top two or three findings, not ten. Run the script with `--examples`: it prints `file:line` for the latest cases, without text. Ask the user before you open them: each case puts up to 3,000 characters of private text into your context, and so at your model provider. Only known key formats are masked, not other secrets or customer data. Then:

```bash
python3 <this skill's folder>/scripts/session_audit.py --show <file>:<line>
```

It shows the call, the error and the names of the next three steps. Read three cases from three sessions. Name the cause in one sentence that a change can fix: a wrong command in a rule file, a script that needs a flag, a path that moved, a tool that prints 20,000 lines. Three cases with three causes are not one finding.

### 6. Change one thing

Fix the lowest layer that works. The table and settings are in [references/changes.md](references/changes.md).

1. **The repository**: make the command work, print less, or say in its error what to run instead. This helps every agent and every person.
2. **A permission or hook**, when it must be allowed, or must happen, every time. A rule file is a request; a hook is enforced.
3. **A setting or skill**: switch a skill or server off, fix a description, move long text into a skill.
4. **One line in CLAUDE.md or AGENTS.md**, last. Each line is read in every session.

Show the diff and name **one number that it should move, and to what** ("`npm test` exit 1: from 14 to under 5 per 100 prompts"). Get a yes: these files change how the agent works for the whole team, or for the user in every repository. Make one change at a time, and write down when it went live.

### 7. Prove it

After about 10 new sessions, with the time from step 6 (for an old change, find it with `git log --format='%cI %s' -- CLAUDE.md`):

```bash
python3 <this skill's folder>/scripts/session_audit.py --days 30 --split 2026-12-20T15:00 --only "npm test"
```

- Judge only the number you named. In a long table some row always looks better. Do not judge total tokens or `usd`: they follow the size of the tasks.
- `chance_pct` is how often a random split of the same sessions differs this much. Above 5, or with fewer than 10 sessions on a side, say "not proven yet" and give the date to look again.
- The script leaves out sessions that ran on both sides, and prints models and versions. If these changed too, you have not proven the rule.
- No better? Take the change out. Rules that do not work still cost tokens.

For traces, use the before and after query. For a faster answer, replay fixed tasks (it costs tokens, so ask): see [references/changes.md](references/changes.md).

## Report

Lead with the two or three findings and what each costs. Then one table: finding, evidence (count, sessions, window), cause, change, number before, number after or the date to check. Say what you could not see: agents without data, spend that is not in the rows, prompts lost in export, a window that is too short. Link the Future AGI project if you used it. Offer next: the same audit monthly, or an alert on the failure rate (the `futureagi-monitoring` skill).
