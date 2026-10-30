---
name: futureagi-trace-coding-agents
description: Trace coding agents themselves (Claude Code, Cursor, Copilot CLI, OpenCode, Goose, Pi, OpenClaw, Antigravity) into Future AGI - nothing to instrument in the user's app.
---

# Tracing coding agents

When the user wants to observe their coding agent rather than their application, nothing in the repo needs instrumenting. Each agent has its own exporter path. Prompt and tool **content is off by default** everywhere, so turn it on only if the user wants it and understands it captures code and prompts.

| Agent | Mechanism | Credentials live in | Content switch | Trace unit | Docs |
| --- | --- | --- | --- | --- | --- |
| Claude Code | Native OpenTelemetry (beta) into a local `otelcol-contrib` ≥ 0.144.0 on `127.0.0.1:4318`, using the docs' collector config. The `env` block of **user** `~/.claude/settings.json` needs `CLAUDE_CODE_ENABLE_TELEMETRY=1`, `CLAUDE_CODE_ENHANCED_TELEMETRY_BETA=1`, `OTEL_TRACES_EXPORTER=otlp`, `OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf` and `OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4318`. A repo's `.claude/settings.json` is ignored for these | Collector env (`FI_API_KEY`, `FI_SECRET_KEY`, `FI_PROJECT_NAME`, `FI_OTLP_ENDPOINT`) | `OTEL_LOG_USER_PROMPTS`, `OTEL_LOG_TOOL_DETAILS`, `OTEL_LOG_TOOL_CONTENT` | One trace per prompt, grouped by session | https://docs.futureagi.com/docs/integrations/coding-agents/claude-code |
| Cursor | hook-to-otlp emitter. `install.sh <project>` or `--user` writes `.cursor/hooks.json` (observe-only hooks) | `~/.config/fi-hook-to-otlp/env` | `FI_HOOK_CAPTURE_CONTENT=1` | One trace per conversation | https://docs.futureagi.com/docs/integrations/coding-agents/cursor |
| GitHub Copilot CLI | Native OpenTelemetry through a `copilot()` shell function: `OTEL_EXPORTER_OTLP_ENDPOINT=https://api.futureagi.com/tracer`, the two headers, and `OTEL_RESOURCE_ATTRIBUTES=project_name=...,project_type=observe` | Shell session | `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=true` | One trace per turn | https://docs.futureagi.com/docs/integrations/coding-agents/github-copilot |
| OpenCode | Plugin `futureagi-otlp.ts` in `.opencode/plugins/` **or** `~/.config/opencode/plugins/`, not both | Shell `FI_*` | `FI_CAPTURE_CONTENT=true` | One trace per session | https://docs.futureagi.com/docs/integrations/coding-agents/opencode |
| Goose | Native OpenTelemetry into a local collector, with traces only (metrics and logs set to `none`) | Collector env | `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=true` | One trace per reply | https://docs.futureagi.com/docs/integrations/coding-agents/goose |
| Pi / Oh My Pi | An extension or hook file (the project must be trusted) | Shell `FI_*` | `FI_CAPTURE_CONTENT=true` | One trace per session | https://docs.futureagi.com/docs/integrations/coding-agents/pi |
| OpenClaw | `diagnostics-otel` plugin plus `openclaw config patch` | `~/.openclaw/.env` | `captureContent` | One trace per agent run | https://docs.futureagi.com/docs/integrations/coding-agents/openclaw |
| Antigravity CLI | hook-to-otlp, `.agents/hooks.json` | `~/.config/fi-hook-to-otlp/env` | `FI_HOOK_CAPTURE_CONTENT=1` | Session | https://docs.futureagi.com/docs/integrations/coding-agents/google-antigravity |

Codex has no documented path yet. If it supports OpenTelemetry export, the generic OTLP settings in [otlp-and-other-languages.md](otlp-and-other-languages.md) apply. Treat that as untested and verify that a trace arrives.

## Notes

- The docs pages pin the versions they were tested on (for example Cursor 3.24.18 on macOS, Copilot CLI 1.0.98, Goose 1.54.0). Newer releases usually work, but check that a trace arrives.
- Claude Code's direct mode, without the collector, loses span types, token counts and PII scrubbing, so prefer the collector.
- The Claude Code cost estimate is too high, because cached tokens are priced at the full rate.
- hook-to-otlp needs Python 3.9 or later and a POSIX shell. For debugging, use `FI_HOOK_LOG_FILE` and `FI_HOOK_DUMP_FILE`, or `FI_HOOK_DISABLED=1` to turn it off. Reference: https://docs.futureagi.com/docs/integrations/coding-agents/hook-to-otlp
- Editing `~/.claude/settings.json` or shell profiles changes the user's global setup. Show the exact diff and get approval first.
