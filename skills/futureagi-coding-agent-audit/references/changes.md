---
name: futureagi-coding-agent-audit-changes
description: Turn a coding agent finding into the smallest change that fixes it - which layer, the exact Claude Code, Codex, Cursor and Gemini CLI setting, how to write a CLAUDE.md or AGENTS.md line that works, and how to test it fairly.
---

# From finding to change

## Which change fits

| Finding | First choice | Not |
| --- | --- | --- |
| The same command fails in many sessions | Fix the script, or make its error say the right command. If that is not possible: one rule line with the exact command | A rule that says "be careful with tests" |
| The agent repeats a failed call | A better error message. For a call that is never right: a permission rule or hook that blocks it and says what to do | More text in the rule file |
| `file changed since read`, `edit text not found` | Often a formatter or a second agent changed the file in between. Run the formatter once at the end, or give each agent its own worktree | A rule to "read files first" |
| `command not found`, `path not found` | Say once in the rule file which package manager, which folder and which environment. Delete old commands from it | A list of all commands |
| One tool returns very large results | Make the command print less (`--quiet`, last lines only), or let a subagent run it and return a summary | A bigger context window |
| `start_context` is high | Move task-specific text out of the rule file into a skill or a path rule. Switch off what is never used | Shorter sentences everywhere |
| `peak_context` is high | New session for each task (`/clear` in Claude Code). Have the agent write its plan to a file before that | A later compaction |
| Skill never loaded | Put the words that people type in its description. Codex 0.176 and later shows the model only the **name** and path, so the name must say the task. Still nothing: remove it | A rule line that repeats the skill |
| Failures rise after a skill loads | Read three cases. Correct the wrong step in the skill; check that its commands still exist | Deleting it on the number alone |
| MCP server never called | Switch it off for this project | |
| MCP server often fails | Look at the error class first: sign-in expired, bad arguments or a timeout each need another fix | |
| Slow tool | Run the small test first, cache, or run it in the background | |

## The settings

Check the name against the installed version before you write it.

| | Claude Code | Codex | Gemini CLI |
| --- | --- | --- | --- |
| Rule file | `CLAUDE.md`. It reads `AGENTS.md` (2.1.277 and later) only when there is no `CLAUDE.md`, `.claude/CLAUDE.md` or `CLAUDE.local.md` here or above, or through a line `@AGENTS.md`. The user's own `~/.claude/CLAUDE.md` does not count | `AGENTS.md`, root to current folder, 32 KiB together (`project_doc_max_bytes`); the rest is cut | `GEMINI.md`, or `context.fileName` |
| Rule for some files only | `.claude/rules/*.md` with `paths:` | `AGENTS.md` in the subfolder | `GEMINI.md` in the subfolder |
| Switch a skill off | `skillOverrides: {"name": "off"}`, or `"user-invocable-only"`. For a skill from a plugin: switch the plugin off | `[[skills.config]]` with `name` or `path`, and `enabled = false` | `skills.disabled` |
| Switch an MCP server off | `/mcp disable <server>` for this project; `disabledMcpjsonServers` for one from `.mcp.json` | `mcp_servers.<id>.enabled = false`, or `disabled_tools` | `mcp.excluded` |
| Must happen every time | `PreToolUse` hook, or `permissions.deny` | hooks, rules | `hooks.BeforeTool` |

Cursor: rules are `.cursor/rules/*.mdc` files (a plain `.md` there is ignored) with `alwaysApply` or `globs`; it also reads `AGENTS.md`.

Vendor pages: https://code.claude.com/docs/en/settings-reference, https://developers.openai.com/codex/config-reference, https://geminicli.com/docs/reference/configuration, https://cursor.com/docs/rules.

Two traps:

- A line in `AGENTS.md` does nothing for Claude Code when the repository, or a folder above it, also has a `CLAUDE.md` that does not import it. One person's own `CLAUDE.local.md` has the same effect, for that person only. This is a common reason for "it ignores my rule", and the script names the file. Fix for all: a line `@AGENTS.md` in that `CLAUDE.md`. Fix for one person: `/config`, Project instructions, `claude-md-and-agents-md`.
- A change to models, MCP servers or plugins in the middle of a session breaks the prompt cache once. Make it between sessions.

## Write a rule that works

One line: when, what exactly, and why if it is not clear.

- Weak: "Always make sure the tests pass."
- Good: "Run one test file with `pnpm vitest run <file>`. `npm test` starts watch mode and never ends."

Before you add a line, search the rule files for the same subject. Two rules that disagree are worse than none, so change the old line. Keep the file under about 200 lines, and take out a line for each one that you add if it is longer.

For a team that wants the same rules and skills in many repositories, Future AGI can version them: https://docs.futureagi.com/docs/skills/guides/agent-contexts and https://docs.futureagi.com/docs/cli/skills.

## Test it fairly

**From real work** (free, slower). One change per commit. The rule file is read when a session starts, so only new sessions count. Compare the number that the change is about, per 100 prompts, with 10 or more sessions on each side. Then look at the guard numbers: `failed_tools_per_100` and `steps_per_prompt` must not get worse. A cheaper agent that fails more is not better.

**By replay** (costs tokens, faster; ask first). Take 5 to 10 real tasks that showed the failure and have a check that a machine can do, such as a test. Run each three times with the old rules and three times with the new ones, each in a fresh worktree at the same commit and with the same model:

```bash
claude -p "<task>" --output-format json --max-budget-usd 2 --no-session-persistence --allowedTools "Bash(npm test *)" Edit   # total_cost_usd and usage are in the result
```

Give both sides the same `--allowedTools`: without a person, every other command is refused and the test measures that. `--no-session-persistence` keeps the replays out of the script's numbers for real work, because it also reads worktrees. Count passed checks first, then cost. With so few runs, call only a clear difference a result.
