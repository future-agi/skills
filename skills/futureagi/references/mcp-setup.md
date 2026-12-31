---
name: futureagi-mcp-setup
description: Connect the hosted Future AGI MCP server (https://api.futureagi.com/mcp, OAuth) to Claude Code, Cursor, Codex, VS Code, Windsurf or Claude Desktop, and confirm it works.
---

# Connecting the Future AGI MCP server

URL: `https://api.futureagi.com/mcp`. Transport: streamable HTTP. Auth: OAuth, with no API key in the config. The browser login opens on first use. On a self-hosted instance, use `<api-origin>/mcp` (`http://localhost:8000/mcp` by default).

If the user installed this repo as a Claude Code, Codex or Cursor **plugin**, the server is already configured by the plugin's `.mcp.json`. Skip to "Confirm it works".

## Per client

| Client | Setup |
| --- | --- |
| Claude Code | `claude mcp add futureagi --transport http https://api.futureagi.com/mcp` (add `--scope user` to make it available in every project). Then run `/mcp` and authenticate. Until then, `claude mcp list` shows it as needing authentication |
| Codex | In `config.toml`: `[mcp_servers.futureagi]` with `url = "https://api.futureagi.com/mcp"`, then authenticate with `codex mcp login futureagi` |
| Cursor | `~/.cursor/mcp.json`: `{"mcpServers": {"futureagi": {"url": "https://api.futureagi.com/mcp"}}}`. One-click install: `cursor://anysphere.cursor-deeplink/mcp/install?name=futureagi&url=<url-encoded URL>` |
| VS Code (Copilot) | `.vscode/mcp.json`: `{"servers": {"futureagi": {"type": "http", "url": "https://api.futureagi.com/mcp"}}}` |
| Windsurf | `~/.codeium/windsurf/mcp_config.json`: `{"mcpServers": {"futureagi": {"serverUrl": "https://api.futureagi.com/mcp"}}}` |
| Claude Desktop / claude.ai | Settings → Connectors → add a custom connector with the URL |

Editing global client config changes the user's setup, so show the exact change and get approval first. Client config formats change; if one of these is rejected, check the client's current MCP docs. The docs page: https://docs.futureagi.com/docs/falcon-ai/guides/use-the-mcp-server

## Confirm it works

1. Call `whoami` and check that the org and workspace are the ones the user expects. Use `list_workspaces` if they have several.
2. Call `list_projects` to confirm data access.
3. If a tool you need is missing, inspect the current OAuth metadata and `tools/list` response before guessing. The catalog and scopes change by deployment; the last checked snapshot had 17 groups, including `skills`, `epoch` and `observability_eval_writes`, in addition to the original product groups. Re-authenticate with the smallest scope profile that covers the workflow, or ask an org admin.
4. An org Owner or Admin can revoke access under Settings → MCP Server.

## Using it well

- Read each tool's input schema before the first call; the server is the source of truth.
- Several list tools take `filters`, `sort_params` and `attribute_keys` as **JSON-encoded strings**.
- Write tools change shared state, and tools marked open-world spend credits. Ask first.
- Don't confuse it with `https://gateway.futureagi.com/mcp`, the Agent Command Center's MCP gateway for your own tools (the `futureagi-gateway` skill).
