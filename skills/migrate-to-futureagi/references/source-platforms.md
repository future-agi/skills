---
name: futureagi-source-platforms
description: Per-platform migration paths into Future AGI (live tracing, history, datasets, prompts, evaluators) and the concept mapping from each platform's objects to Future AGI's.
---

# Source platforms

## Concept map

| Concept | Langfuse | LangSmith | Braintrust | Arize / Phoenix | Raindrop | Future AGI |
| --- | --- | --- | --- | --- | --- | --- |
| A request | trace | run (root) | log / root span | trace | event | **trace** |
| A step | observation (span, generation, event) | run (child) | span | span | span | **span** (`gen_ai.span.kind`: llm, tool, retriever, agent, chain, ...) |
| A conversation | session | thread | (metadata) | session | conversation (`convoId`) | **session** (`session.id`) |
| An end user | user | (metadata) | (metadata) | user | user | **user** (`user.id`) |
| A quality signal | score | feedback | score (scorer output) | evaluation / annotation | signal | **eval result** or **annotation score** |
| An automated grader | LLM-as-judge evaluator | evaluator | scorer | eval | signal classifier | **eval template**, plus an eval config and **eval task** for traces |
| A test set | dataset | dataset | dataset | dataset | (none) | **dataset** (columns and rows) |
| A comparison | experiment or dataset run | experiment | experiment | experiment | (none) | **experiment** |
| A managed prompt | prompt (versions, labels) | prompt (commits, tags) | prompt / function | prompt | (none) | **prompt template** (versions, labels) |
| Human review | annotation queue | annotation queue | review | annotation | (none) | **annotation queue**, labels, scores |
| Production issues | (none) | (none) | topics | (none) | issues / stumbles | **error feed** clusters |

## Paths per platform

| Source | Live tracing | Historical traces | Docs |
| --- | --- | --- | --- |
| **Langfuse** | Re-instrument with traceAI. There's no live bridge from the Langfuse SDK. Note that the docs' "Langfuse integration" page goes the other way: it writes Future AGI evals into Langfuse | **Platform import**: a UI connection with host, `pk-lf-...` and `sk-lf-...` that backfills (all, by date range, or new only) and then syncs every 1 to 30 minutes. It maps one Langfuse project to one Future AGI project and is idempotent. Traces, observations, token, cost and model data, and scores (as eval logs) come across. Use an org-level key to see every project | https://docs.futureagi.com/docs/get-started/migrate/langfuse and https://docs.futureagi.com/docs/integrations/import/langfuse |
| **LangSmith** | LangSmith's OTel mode exports to Future AGI's OTLP endpoint (`LANGSMITH_OTEL_ENABLED=true`, `LANGSMITH_OTEL_ONLY=true` to send only to Future AGI). The I/O panels may look sparse until you move to traceAI | No import. Export runs from LangSmith and keep them only where needed (for example as dataset rows) | https://docs.futureagi.com/docs/integrations/langsmith |
| **Arize Phoenix / OpenInference** | Point the OpenInference OTLP exporter at Future AGI. Only the Python OpenAI instrumentor is documented; other OpenInference instrumentors may need traceAI | No import | https://docs.futureagi.com/docs/integrations/import/openinference |
| **OpenLLMetry (Traceloop)** | `TRACELOOP_BASE_URL` (origin only) plus `TRACELOOP_HEADERS` | n/a | https://docs.futureagi.com/docs/integrations/otel/openllmetry |
| **Braintrust** | Re-instrument with traceAI. If the app uses Braintrust's OTel export, you can point that at Future AGI as a bridge | No import. Use the Braintrust API or `bt` CLI to export datasets and experiment rows | (none) |
| **Raindrop** | Re-instrument with traceAI. Map `begin()`/`finish()` call sites to instrumentor spans, `convoId` to `session.id`, and `userId` to `user.id` | No import. Rebuild signals as eval templates or error-feed triage | (none) |
| **Helicone / other proxies** | If it's a proxy, swap the base URL to Future AGI's gateway (the `futureagi-gateway` skill) and add traceAI for app-side spans | No import | (none) |

## Concept gotchas

- **Scores aren't eval results.** Imported Langfuse scores arrive as eval logs on the trace, so historical charts work. New scoring should come from Future AGI eval tasks, so the series continues under one definition.
- **Braintrust scorers and Langfuse evaluators** usually map to a custom eval template (`llm` or `code` type). Their output scales may differ (0 to 1 versus pass/fail). Pick the Future AGI `output_type` deliberately and record the conversion.
- **Raindrop signals and issues** map best to error-feed clusters plus online eval tasks. There's no one-to-one equivalent of a regex or "instrumented" signal; use a `code` eval template or a deterministic local metric.
- **Phoenix spans** use OpenInference attribute names. Future AGI accepts them through OTLP, but dashboards and evals key off Future AGI conventions, so migrate to traceAI for long-term use.
