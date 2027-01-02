---
name: futureagi-trace-coding-agents
description: Connect a coding agent itself (Claude Code, Codex, Cursor, Copilot, OpenCode, Goose, Pi, OpenClaw, Antigravity, Grok Build, Gemini CLI) to Future AGI, with prompts and code kept out of the traces - nothing to instrument in the user's app.
---

# Tracing coding agents

One command connects each agent. This page covers connection and privacy only. To audit what the agents do (waste, failures, unused skills), or when a trace is incomplete, use the `futureagi-coding-agent-audit` skill.

## Turn content off before the first session

With `@traceai/agents` 0.1.0, content capture is **on by default**: prompts, replies and tool input and output, up to 20,000 characters per field. Redaction covers known key formats, not customer data or unusual secrets. Older guides that say "off by default" describe the retired collector and hook recipes.

```bash
npx @traceai/agents setup claude --project coding-agents --no-capture-content
```

- Use this form unless the user chose content after you explained it. Model names, tool names, times, token counts and a hashed session ID are still sent.
- Check the output for `Capture: structure only` and the right destination. Without the flag, setup keeps the saved choice, or turns content on if there is none.
- `FI_AGENT_CAPTURE_CONTENT` in the agent's environment beats the saved choice **both ways**: `false` turns content off for that process, and `true` turns it on even where the user and the repository turned it off. Check that no shell profile sets it to `true`.
- A repository's config can turn content off, never on.
- `disable` and `uninstall` stop new data. They don't delete traces already sent.

## Set up

1. Setup changes the user's global agent config (hooks or a plugin) and saves the keys under `~/.config/futureagi/agents/`. Say so and get a yes.
2. The keys go into hidden prompts, so the user runs the command in their own terminal, unless `FI_API_KEY` and `FI_SECRET_KEY` are already in the environment.
3. Remove the old collector or copied hooks for that agent first, or each turn is recorded twice. Claude Code stops with `NATIVE_TRACING_CONFLICT` while its own beta tracing is on.
4. Restart open sessions, do one small task that uses a tool, and send a second prompt (Claude Code finishes a trace only then, or at the end of the session).
5. Fetch the trace. It needs model spans with tokens, and tool spans. An accepted export doesn't prove that.

| Agent | Setup name | Watch out for |
| --- | --- | --- |
| Claude Code | `claude` | |
| Codex CLI | `codex` | The user must approve the hooks in `/hooks` |
| Cursor IDE and CLI | `cursor` | Print mode (`-p`) is partial |
| Copilot CLI | `copilot` | Traced only when started with `npx @traceai/agents run copilot` |
| Copilot in VS Code | `copilot-vscode` | Reload the window |
| OpenClaw | `openclaw` | Traced only when started with `npx @traceai/agents run openclaw -- agent --local ...` |
| OpenCode | `opencode` (V2), `opencode-v1` | Never install both |
| Antigravity, Goose, Pi, Oh My Pi, Grok Build, Hermes | `antigravity`, `goose`, `pi`, `oh-my-pi`, `grok`, `hermes` | |
| Gemini CLI | none: local collector recipe | Content is removed by the collector. `OTEL_EXPORTER_OTLP_ENDPOINT` and `GEMINI_TELEMETRY_OTLP_ENDPOINT` bypass it, so unset them |
| Kiro, Augment Code | none: hook recipe | Content is off unless `FI_HOOK_CAPTURE_CONTENT=1` |

**One repository only:** `--scope project` works for Claude Code, Cursor, Copilot CLI, Goose, Pi, OpenClaw and OpenCode V1. Codex, Antigravity, Grok Build and OpenCode V2 refuse to install with it. They install for the whole user, and a config file in the repository can only change the project or turn content off there.

Host versions, config files and hosted agents (not supported): https://docs.futureagi.com/docs/integrations/coding-agents, with one page per agent.
