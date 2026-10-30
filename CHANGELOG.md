# Changelog

## 0.1.1 (2026-10-30)

Corrections from an independent source-level verification pass: 39 findings, each confirmed by a second reviewer against the shipped packages and platform source.

- **tracing**:
  - `TraceConfig` and context helpers don't reach raw-tracer integrations (Pydantic AI, AutoGen, vector stores).
  - The helper decorators lose context on `async def`.
  - `LangGraphInstrumentor` is a no-op.
  - The Fireworks and vLLM instrumentors patch OpenAI clients only.
  - Agno and BeeAI need their extras.
  - Pipecat needs `enable_tracing=True`.
  - Vector-store spans aren't retriever spans.
  - OTLP gzip is HTTP-only, and the project can also come from an `X-Project-Name` header.
- **evals**:
  - The LLM engine needs `prompt=`.
  - A batch shares one engine.
  - `contains_valid_link` uses the network.
  - `failed_only` retries only errored experiment cells.
  - Eval tags run server-side and only for EXPERIMENT projects.
  - The `evaluate_pipeline` example is now valid Python.
  - `agent-learn baseline`/`compare` usage is fixed.
- **agent-improvement**:
  - The baseline step replays the current agent before scoring.
  - Optimizer config keys and run statuses match the API.
- **gateway**:
  - Protect flash-mode result shapes, and its unusable list input.
  - Streaming post-stage guardrails.
  - `GatewayConfig` cache and timeout fields still work.
  - `x-agentcc-complexity-override` isn't honored.
  - Guardrail-header attribution is fixed.
- **simulate**: corrected `init`/`run` paths and the `replay`/`shrink` semantics.
- **prompts**: MCP prompt tools handle metadata only; versions and labels go through the SDK.
- **shared**:
  - Self-hosted processes keep `FI_BASE_URL` on the API origin (Protect ignores `fi_base_url=`) and give the tracer an explicit `HTTPSpanExporter` endpoint.
  - Docs source paths may be `<path>.mdx` or `<path>/index.mdx`.
- New regression checks in `tests/` for the testable corrections.

## 0.1.0 (2026-10-30)

First release.

- Skills: `futureagi` (hub), `futureagi-tracing`, `futureagi-evals`, `futureagi-investigate`, `futureagi-agent-improvement`, `futureagi-simulate`, `futureagi-prompts`, `futureagi-gateway`, `migrate-to-futureagi`.
- Checked against `agent-learning-kit` 0.3.4, `fi-instrumentation-otel` 1.1.0, `traceAI-*` (Oct 2026), `futureagi` 0.6.13, `@future-agi/sdk` 0.1.2, `agentcc` 1.0.0, `@agentcc/client` 1.0.0, and the hosted MCP catalog (107 tools, 14 groups).
- Plugin packaging for Claude Code (marketplace), Codex and Cursor, with the hosted MCP server bundled.
- `scripts/validate.py`, `scripts/sync_shared.py`, smoke tests and CI.
