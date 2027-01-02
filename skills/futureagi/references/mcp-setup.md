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

## Choose what the agent may see

The plain URL is right for almost everyone. Add options to it only for a reason. **Older servers ignore all of them and list every tool**, so check with a `tools/list` before you rely on one, above all on `read_only`:

| URL | What it does |
| --- | --- |
| `.../mcp` | About 30 common tools, plus `search_tools`, `run_read_tool` and `run_write_tool`, which reach every other tool |
| `.../mcp?read_only=true` | Nothing that creates, changes, runs or deletes, neither listed nor callable. Use it for a first look, for production workspaces and for unattended agents |
| `.../mcp?toolsets=core,simulation` | The common tools plus a whole group. Groups: `evaluations`, `datasets`, `annotations`, `optimization`, `observability`, `observability_eval_writes`, `error_feed`, `experiments`, `agents`, `simulation`, `epoch`, `prompts`, `skills`, `usage`, `gateway`, `dashboards` |
| `.../mcp?toolsets=all` | Every tool, for clients that search tools by themselves |

A client that can't change the URL can send the headers `X-MCP-Toolsets` and `X-MCP-Read-Only`. These options narrow what is shown; they never add rights that the sign-in didn't grant.

For a script or CI without a browser, send an API key as the headers `X-Api-Key` and `X-Secret-Key`, read from the environment. Never write the values into a config file that is committed.

## Confirm it works

1. Call `whoami` and check that the org and workspace are the ones the user expects. Use `list_workspaces` if they have several.
2. Call `list_projects` to confirm data access.
3. If a tool is not in the list, call `search_tools` with the task in plain words. If the server has no `search_tools`, or it finds nothing, the group behind the tool probably wasn't granted: authenticate again and grant it, or ask an org admin.
4. An org Owner or Admin can revoke access under Settings → MCP Server.

## Using it well

- Read a tool's input schema before the first call; the server is the source of truth.
- Several list tools take `filters`, `sort_params` and `attribute_keys` as **JSON-encoded strings**.
- Let the client run read tools without asking (`run_read_tool` refuses anything that writes), and keep asking before `run_write_tool` and every write tool: they change shared state, and those marked open-world spend credits.
- Don't confuse it with `https://gateway.futureagi.com/mcp`, the Agent Command Center's MCP gateway for your own tools (the `futureagi-gateway` skill).
