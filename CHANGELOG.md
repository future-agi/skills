# Changelog

## 0.1.1 (unreleased)

- `futureagi-tracing`: plan spans from the evals the user will run (ask what a good answer does; retrieval, tool, session and root-span rows) and audit that eval data is present. Python retrieval spans with `get_retriever_attributes` (keys `content`, `id`, `score`; checked on `fi-instrumentation-otel` 1.3.2).
- `futureagi-evals`: online evals list the mappable fields first and map each input to one field.
- `futureagi-tracing`, `migrate-to-futureagi`: with a second OTLP exporter, pass Future AGI keys to its own exporter, not `OTEL_EXPORTER_OTLP_*HEADERS`.
- Tests: retrieval document keys; OTLP header isolation.

## 0.1.0 (2026-10-30)

First release.

- Skills: `futureagi` (hub), `futureagi-tracing`, `futureagi-evals`, `futureagi-investigate`, `futureagi-agent-improvement`, `futureagi-simulate`, `futureagi-prompts`, `futureagi-gateway`, `migrate-to-futureagi`.
- Checked against `agent-learning-kit` 0.3.4, `fi-instrumentation-otel` 1.1.0, `traceAI-*` (Oct 2026), `futureagi` 0.6.13, `@future-agi/sdk` 0.1.2, `agentcc` 1.0.0, `@agentcc/client` 1.0.0, and the hosted MCP catalog (107 tools, 14 groups).
- Plugin packaging for Claude Code (marketplace), Codex and Cursor, with the hosted MCP server bundled.
- `scripts/validate.py`, `scripts/sync_shared.py`, smoke tests and CI.
