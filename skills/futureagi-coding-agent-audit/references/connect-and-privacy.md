---
name: futureagi-coding-agent-audit-connect
description: Send coding agent sessions (Claude Code, Codex, Cursor, Gemini CLI, Antigravity) to Future AGI with content off, prove that they arrive complete, and know what each exporter leaves out or loses without an error.
---

# Connect coding agents, with privacy first

Claude Code was checked by exporting real 2.1.358 sessions with `@traceai/agents` 0.1.0 to a local endpoint; the other agents by reading their exporters and guides. The current steps for each agent are in https://docs.futureagi.com/docs/integrations/coding-agents.

## What leaves the machine

| Mode | Sent |
| --- | --- |
| Local script | nothing by the script. The agent, and so its model provider, sees the names and counts that it prints |
| Tracing with `--no-capture-content` | model names, tool names, times, token counts, success or error, hashed session ID, an opaque user ID, tool call IDs |
| Tracing by default | all of that, plus prompts, replies and tool input and output, up to 20,000 characters per field. Known key formats are redacted; customer data, internal URLs and unusual secrets are not |

- Older guides and skills say that content is off by default. With `@traceai/agents` it is **on**.
- Content off at user level wins: a repository's config can lower capture, never raise it. One exception: `FI_AGENT_CAPTURE_CONTENT=true` in the environment turns content on again, so check that it is unset. Running setup again keeps the saved choice.
- `disable` and `uninstall` stop new data. They do not delete traces that were already sent.
- For a team: say what is collected before you turn it on, and let each person run setup on their own machine.

## Set up

```bash
npx @traceai/agents setup claude --project coding-agents --no-capture-content --scope project   # or: cursor, copilot. Without --scope project: codex, antigravity, opencode
```

1. Show the user what changes: user-level hooks (`~/.claude/settings.json`, `~/.cursor/hooks.json`, a Codex plugin) and a key file under `~/.config/futureagi/agents/`. Without `--scope project`, **every** repository on the machine is traced; Codex, Antigravity and OpenCode V2 refuse the flag, so there it is all or nothing. With it, Claude Code sends only the repository where setup ran and gets a file `.claude/futureagi.json` there (no keys in it). For another agent, prove the same with one session in a second repository. Get a yes.
2. Without keys the command stops at `CREDENTIALS_REQUIRED` and installs nothing. It asks for keys in hidden prompts, so the user must run it in their own terminal, unless `FI_API_KEY` and `FI_SECRET_KEY` are already in the environment. Never take keys in chat.
3. Read its output: the line `Capture: structure only` must be there, and the destination must be the right one.
4. Codex: the user must also approve the hooks in `/hooks`. All agents: restart open sessions.

Node.js 22.16+ (22.x) or 24 is needed. `UNSAFE_DIRECTORY` means that `~/.claude` or `~/.config` is a symlink, as dotfile managers make them; use a real directory. `NATIVE_TRACING_CONFLICT` means that Claude Code's own OpenTelemetry tracing is still on.

**Gemini CLI** has no setup command. It needs a local OpenTelemetry Collector with the config from https://docs.futureagi.com/docs/integrations/coding-agents/gemini-cli. That config removes content. Two variables, `OTEL_EXPORTER_OTLP_ENDPOINT` and `GEMINI_TELEMETRY_OTLP_ENDPOINT`, send around the collector and its filter: unset them.

## Prove that it works

An accepted export is not a complete trace. Do one small real task that uses a tool, send a second prompt (Claude Code finishes a trace only at the next prompt or at the end of the session), then check both sides:

1. `npx @traceai/agents status claude --json`: `"privacy": "structure-only"`, `delivery.exported` above 0, **`delivery.dropped` equal to 0**, and no `lastError`.
2. In Future AGI: `list_projects`, `search_traces` for the project, then `get_trace`. The trace needs a root (`claude`), model spans with tokens (`claude.generation`), and tool spans. A root alone is a failure.

| You see | Meaning | Do |
| --- | --- | --- |
| Only the root span; `dropped` above 0, but `issues: []` and exit code 0 | The platform refused the batch with the model and tool spans. A bug in platform v1.68.3: https://github.com/future-agi/future-agi/issues/18337. The issue was closed on 31 December 2026, when the fix was merged. v1.68.3 is older and doesn't have the fix | On v1.68.3 use the local script. On a later release, test again |
| `CAPTURE_TRANSCRIPT_LIMIT` | A prompt with more than 240 model and tool calls. Claude Code's exporter drops that **whole prompt** | See below |
| Tools but no tokens in Cursor | `cursor-agent -p` print mode, or the transcript is late | Use the interactive CLI, wait 30 seconds |
| Nothing for old sessions | There is no backfill | Use the local script for the time before setup |

## What the traces cannot tell you

| Agent | Tool names | Long prompts (over 240 steps) | Other limits |
| --- | --- | --- | --- |
| Claude Code | Built-in tools by name. All MCP tools are `mcp_other`, others are `tool`. A `Skill` span says which skill only in `input.value`, so only with content on | Lost | Model span times are not API latency. Tool time can include the wait for approval |
| Codex | Full names, MCP tools too | Over 240 model and tool events: one root span with `fi.agent.gap` = `SPAN_DETAIL_LIMIT` and token totals, no steps | |
| Cursor | Eight built-in names. MCP and other tools are `MCP` or `custom` | Cut much earlier, after 128 hook events or 64 tools, with a gap code | Tokens are one total per prompt. In Auto mode the model is `default` |
| Antigravity | Full names | As Codex | No real tool time |
| Gemini CLI | Full names | Sent | With `gemini -p` each model call is its own trace, so count by session, not by trace. No cached tokens. A tool that returns an error can still have status `OK`, so failure rates are too low |

The prompts that are lost are the most expensive ones. The script shows how many there are (`prompts_over_export_limit`) and what share of the cost they hold (`their_usd_share_pct`). When that share is large, do not use token totals from the traces: use the script, and say so in the report.

"No loads" in the Future AGI Skills library is no proof either: the exporters of these agents do not send the field from which the library reads a skill load, not even with content on.
