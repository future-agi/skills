---
name: futureagi-otlp-and-other-languages
description: Send traces to Future AGI from Java, C#, raw OpenTelemetry, or existing OpenLLMetry/OpenInference/LangSmith instrumentation via OTLP.
---

# OTLP and other languages

## OTLP endpoint (cloud)

| Setting | Value |
| --- | --- |
| Traces URL | `https://api.futureagi.com/tracer/v1/traces` (OTLP/HTTP protobuf). As a generic `OTEL_EXPORTER_OTLP_ENDPOINT`, use `https://api.futureagi.com/tracer`, and the SDK appends `/v1/traces` |
| Headers | `X-Api-Key: $FI_API_KEY`, `X-Secret-Key: $FI_SECRET_KEY` |
| Resource attributes | `project_name=<name>` (**required**: HTTP 400 without it) and `project_type=observe`. A missing project is created on first use |
| Signals | Traces only, no metrics or logs |
| Compression | gzip works on cloud and on self-hosted v1.56.0 or later. `none` always works |
| gRPC | `https://grpc.futureagi.com` |

Self-hosted: the collector listens on `:4318` (`/v1/traces` or `/tracer/v1/traces`). The old `/api/public/otel/...` route doesn't ingest spans.

Status codes: 400 means `project_name` is missing (or gzip on an old self-hosted build). 401 means bad keys. **A 200 can still mean dropped spans** when the project can't be resolved for the key, so always confirm the trace arrived.

Example environment for any OpenTelemetry SDK:

```bash
OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=https://api.futureagi.com/tracer/v1/traces
OTEL_EXPORTER_OTLP_TRACES_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_TRACES_HEADERS="X-Api-Key=${FI_API_KEY},X-Secret-Key=${FI_SECRET_KEY}"
OTEL_RESOURCE_ATTRIBUTES="project_name=support-bot-prod,project_type=observe"
```

If the app already has an OpenTelemetry pipeline (Datadog, Honeycomb, Grafana), add Future AGI as a **second exporter**, either a span processor or an OTel Collector pipeline. Don't install a competing tracer provider.

With a second exporter, don't put the Future AGI keys in `OTEL_EXPORTER_OTLP_HEADERS` or `OTEL_EXPORTER_OTLP_TRACES_HEADERS`: every OTLP exporter in the process reads them, so the other vendor receives the Future AGI keys too (checked with `opentelemetry-exporter-otlp-proto-http` 1.45.2). Pass them to the Future AGI exporter only, and add `project_name` and `project_type` to the provider's `Resource`:

```python
provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(
    endpoint="https://api.futureagi.com/tracer/v1/traces",
    headers={"X-Api-Key": os.environ["FI_API_KEY"], "X-Secret-Key": os.environ["FI_SECRET_KEY"]})))
```

## Existing LLM instrumentation

| Already using | Path | Docs |
| --- | --- | --- |
| OpenLLMetry (Traceloop) | `TRACELOOP_BASE_URL` set to the origin only, plus `TRACELOOP_HEADERS` (percent-encoded `X-Api-Key=...,X-Secret-Key=...`) | https://docs.futureagi.com/docs/integrations/otel/openllmetry |
| Arize OpenInference | Point its OTLP exporter at Future AGI. Only the Python OpenAI instrumentor is documented as supported | https://docs.futureagi.com/docs/integrations/import/openinference |
| LangSmith | `LANGSMITH_TRACING=true`, `LANGSMITH_OTEL_ENABLED=true`, `LANGSMITH_OTEL_ONLY=true`. Create a `TracerProvider` with `project_name` before `langsmith.Client()`. Input and output arrive only as `gen_ai.*` attributes, so the I/O panels can look empty | https://docs.futureagi.com/docs/integrations/langsmith |
| Langfuse | Not an exporter path; use the platform's Langfuse import (the `migrate-to-futureagi` skill) | https://docs.futureagi.com/docs/integrations/import/langfuse |

For long-term quality, recommend switching to traceAI instrumentors once data flows: they set Future AGI span kinds and attributes that evals and dashboards rely on.

## Java

- traceAI Java isn't on Maven Central. Use JitPack: repository `https://jitpack.io`, coordinates `com.github.future-agi.traceAI:<artifact>:main-SNAPSHOT`.
- The `v1.0.0` tag fails to build on JitPack, and the README's `ai.traceai:...:0.1.0` coordinates don't resolve.
- Modules cover the core, providers, vector DBs, LangChain4j, Spring AI and a Spring Boot starter.
- Pin a commit SHA instead of `main-SNAPSHOT` for reproducible builds.
- Source: https://github.com/future-agi/traceAI/tree/main/java

## C#

- NuGet package `fi-instrumentation-otel` 1.0.0, targeting net10.0.
- Source: https://github.com/future-agi/traceAI/tree/main/csharp

## Any other language

Use that language's OpenTelemetry SDK with the OTLP settings above, and set span attributes following the semantic conventions: https://docs.futureagi.com/docs/sdk/tracing/semantic-conventions. At minimum, set `gen_ai.span.kind`, the model name, token counts, input and output, `session.id` and `user.id`.
