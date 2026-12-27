# Changelog

## 0.1.2 (2026-12-02)

- `futureagi-simulate`: the platform flow over MCP uses the versioned agent and environment tools. Platform agents build directly with `preflight_environment_build` and `create_environment_build`; code agents go through `scan_agent_source`, `connect_agent`, `change_agent_version` and `get_build_preflight`; runs use `run_environment`, `list_run_calls` and `get_run_analytics`. The retired scenario, run-test and execution tools are gone from every skill.
- `futureagi-simulate`: the flow reuses an agent's built environment, sends `env_values` when connecting a code agent, retries failed checks and builds, and reads runs by `test_execution_id` and `run_test_id`.
- The MCP server note says about 218 tools in 16 groups, adding `skills` and `epoch`.

## 0.1.0 (2026-10-30)

First release.

- Skills: `futureagi` (hub), `futureagi-tracing`, `futureagi-evals`, `futureagi-investigate`, `futureagi-agent-improvement`, `futureagi-simulate`, `futureagi-prompts`, `futureagi-gateway`, `migrate-to-futureagi`.
- Checked against `agent-learning-kit` 0.3.4, `fi-instrumentation-otel` 1.1.0, `traceAI-*` (Oct 2026), `futureagi` 0.6.13, `@future-agi/sdk` 0.1.2, `agentcc` 1.0.0, `@agentcc/client` 1.0.0, and the hosted MCP catalog (107 tools, 14 groups).
- Plugin packaging for Claude Code (marketplace), Codex and Cursor, with the hosted MCP server bundled.
- `scripts/validate.py`, `scripts/sync_shared.py`, smoke tests and CI.
