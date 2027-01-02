---
name: futureagi-tracing-python
description: Python traceAI setup - register(), instrumentors, FITracer spans and decorators, context helpers, masking with TraceConfig, and flushing (checked against fi-instrumentation-otel 1.5.3).
---

# Python tracing setup

Install the core plus one package per framework (see [python-frameworks.md](python-frameworks.md)):

```bash
pip install "fi-instrumentation-otel>=1.5.3" traceAI-openai     # gRPC transport: fi-instrumentation-otel[grpc]
```

## Register once, at startup, before the first model call

```python
from dotenv import load_dotenv; load_dotenv()          # optional (python-dotenv); keys must be set before register()
from fi_instrumentation import register
from fi_instrumentation.fi_types import ProjectType
from traceai_openai import OpenAIInstrumentor

trace_provider = register(
    project_type=ProjectType.OBSERVE,                  # default is EXPERIMENT
    project_name="support-bot-prod",                   # else FI_PROJECT_NAME, else "DEFAULT_PROJECT_NAME"
)
OpenAIInstrumentor().instrument(tracer_provider=trace_provider)   # without tracer_provider: zero spans
```

`register()` parameters, all keyword-only:

- `project_name`, `project_type` (`EXPERIMENT` or `OBSERVE`), `project_version_name` (EXPERIMENT only)
- `eval_tags` (EXPERIMENT only; makes network calls)
- `metadata`
- `batch=True`
- `set_global_tracer_provider=False`
- `headers`
- `verbose=True`, which prints a banner: to stderr since 1.5.3, before that to stdout, so pass `False` for stdio servers
- `transport=Transport.HTTP` (`from fi_instrumentation import Transport`, **not** from `fi_types`)
- `semantic_convention`
- the 1.1.0 tuning options `max_queue_size`, `schedule_delay_millis`, `max_export_batch_size`, `export_timeout_millis`, `span_exporter`, `timeout`, `sampler` and `span_limits`
- `trace_config` (1.5.3 and later; see Masking)

Environment:

- `FI_API_KEY` and `FI_SECRET_KEY` (both required)
- `FI_BASE_URL` (default `https://api.futureagi.com`; HTTP export goes to `{FI_BASE_URL}/tracer/v1/traces`, and any path you add is replaced)
- `FI_TRACES_URL` (1.5.0 and later): the collector's origin, when it isn't the one in `FI_BASE_URL`, as on a self-hosted instance
- `FI_GRPC_URL` (default `https://grpc.futureagi.com`). Since 1.5.3 there is no default when `FI_BASE_URL` or `FI_TRACES_URL` names another host: gRPC then sends nothing and logs one warning
- `FI_PROJECT_NAME`

Where to put it: the app's entry point (`main.py`, the ASGI/WSGI factory, the worker bootstrap), executed once per process. With pre-fork servers (gunicorn, uWSGI, Celery), register in the post-fork or worker-init hook so each worker has its own exporter.

## Context: sessions, users, metadata, tags, prompt version

```python
from fi_instrumentation import using_attributes, using_session, using_user, using_metadata, using_tags

with using_attributes(session_id=conv.id, user_id=user.id,
                      metadata={"route": "refunds", "tier": user.plan}, tags=["prod"]):
    reply = agent.run(message)
```

- Each helper works with `with` and `async with`. The decorator form also works, with these limits in older versions: `async def` and async generators silently lose the context below `fi-instrumentation-otel` 1.3.2, and sync generators below 1.5.3. There, use `with` or `async with` inside the function. They set `session.id` (and `gen_ai.conversation.id`), `user.id`, `metadata` and `tag.tags`.
- `using_attributes(prompt_template=, prompt_template_label=, prompt_template_version=, prompt_template_variables=)`, or `using_prompt_template(template=, label=, version=, variables=)`, links spans to a managed prompt.
- They reach **FITracer spans and instrumentors built on FITracer** (OpenAI, Anthropic, LangChain and most others). Spans from a raw OpenTelemetry tracer don't pick them up. Older packages write such spans, for example Pydantic AI before 0.2.0 and `traceAI-pinecone` up to 0.1.1. Upgrade those, set the attributes explicitly on your own raw spans, and verify them in a real trace.

## Manual spans for steps no instrumentor covers

```python
from fi_instrumentation import FITracer
from fi_instrumentation.fi_types import FiSpanKindValues

tracer = FITracer(trace_provider.get_tracer(__name__))

@tracer.agent                                 # also @tracer.chain and @tracer.tool(name=, description=, parameters=)
def handle(message: str) -> str: ...

with tracer.start_as_current_span("route-request", fi_span_kind=FiSpanKindValues.CHAIN) as span:
    span.set_input(message)
    route = pick_route(message)
    span.set_output(route)
```

- Span kinds: `TOOL`, `CHAIN`, `LLM`, `RETRIEVER`, `EMBEDDING`, `AGENT`, `RERANKER`, `GUARDRAIL`, `EVALUATOR`, `CONVERSATION`, `VECTOR_DB`, `A2A_CLIENT`, `A2A_SERVER` and `UNKNOWN`. The attribute key is `gen_ai.span.kind`; use `SpanAttributes` constants rather than hardcoded strings. Docs that show `fi.span.kind` for Python are out of date.
- `set_input` and `set_output` raise `ValueError` on a span created without `fi_span_kind`.
- Decorators support plain and `async def` functions, and since 1.3.2 generators. The output of a decorated generator is only the **last item** it yielded. For the whole text, open the span inside the function body and call `set_output`.
- There's no `@tracer.llm`. Model calls should come from an instrumentor.

## Masking

Pass `TraceConfig(hide_inputs=..., hide_outputs=..., hide_input_messages=..., hide_output_messages=..., hide_input_images=..., hide_input_text=..., hide_output_text=..., hide_embedding_vectors=..., hide_llm_invocation_parameters=..., base64_image_max_length=..., pii_redaction=...)` to FITracer-based instrumentors: `Instrumentor().instrument(tracer_provider=tp, config=cfg)`. Or set `FI_HIDE_*=true` and `FI_PII_REDACTION=true` in the environment.

- **Spans that traceAI didn't write** (a raw OpenTelemetry tracer, LiveKit's and Pipecat's own spans) ignore `config`. Since `fi-instrumentation-otel` 1.5.3 the Future AGI exporter applies the hide settings to them too, from `FI_HIDE_*` or `register(trace_config=cfg)`. It only hides: what isn't hidden leaves unchanged, with any personal data and API keys in it. Redact that yourself before you write the span.
- **LiveKit's and Pipecat's spans** are the exception: the attribute mapping (`traceAI-livekit` 0.2.2, `traceAI-pipecat` 0.1.4) also replaces API keys and, when you turn it on, personal data. For Pipecat, turn it on with `FI_PII_REDACTION=true` in the environment: `register(trace_config=cfg)` doesn't do it there.
- Older versions leak: Pydantic AI before 0.2.0 and AutoGen before 0.2.1 export prompts although `config` hides them. Upgrade before you enable them on sensitive paths.
- Since 1.5.3 known formats of API keys and tokens are replaced with `<API_KEY>` by default, but only in spans written through FITracer and in LiveKit's and Pipecat's mapped spans. `FI_SECRET_REDACTION=false` turns that off.
- Depending on the option, a hidden attribute is either **omitted** or replaced with `__REDACTED__`. PII redaction swaps in entity tokens such as `<EMAIL_ADDRESS>`.
- Always check the exported attributes in a real trace.

## Flush and shutdown

- Servers: `register()` flushes at a normal exit (`atexit`). Since 1.2.2 it installs no signal handlers, and a plain SIGTERM skips `atexit`, so stopping a container loses the last batch. Call `trace_provider.shutdown()` in the framework's shutdown hook. (1.1.0 and older catch SIGINT and SIGTERM themselves and call `sys.exit(0)`.)
- Scripts, notebooks, serverless, CLIs: call `trace_provider.force_flush()` before returning, or use `batch=False` for simple processing.
- `instrument()` runs once per process. A second call warns and does nothing. A library version the instrumentor doesn't support logs an error and leaves the library uninstrumented, so check the logs.

## Framework notes

- **OpenAI**: patches the client class, so clients created before `instrument()` are still traced.
- **OpenAI streaming**: without `stream_options={"include_usage": True}` in the request, the span has no tokens, so no cost. That changes the app's request and adds a last chunk with empty `choices`, so ask first.
- **Anthropic**: use `traceAI-anthropic` 0.1.15 or later. It records `messages.create()`, `stream()` and `parse()`, and the same three on `beta.messages`, each with one complete span. Up to 0.1.14 only `messages.create()` leaves a span; the others leave none, and no warning. Only if you can't upgrade, and with `anthropic` 1.14 or later: `Anthropic(open_telemetry={"tracer_provider": trace_provider})` adds the SDK's own spans, which have model and tokens, but no span kind, session, user, input or output. Remove the option after the upgrade.
- **LiteLLM**: instrument **before** `from litellm import completion`, or call `litellm.completion(...)`.
- **LangChain and LangGraph**: `LangChainInstrumentor` covers both. Don't also add the OpenAI instrumentor for the same calls: each call then leaves two spans with the same tokens, so sums double. The model names can differ (`gpt-4o-mini` and `gpt-4o-mini-2024-07-18`), which hides it.
- **OpenAI Agents SDK**: by default it replaces the SDK's own trace processors (`exclusive_processor=True`).
- **Agno and BeeAI**: install `traceai-agno[agno]` / `traceai-beeai[beeai]`, which pull in the OpenInference bridges, and call `configure_*_tracing(tracer_provider=tp)` before importing the framework. Without the bridge they silently do nothing.
- **Strands**: `configure_strands_tracing(tracer_provider=tp)` hooks Strands' native `StrandsTelemetry`; there's no OpenInference dependency.
- **LiveKit and Pipecat**: call `register(..., set_global_tracer_provider=True)`, then `enable_fi_attribute_mapping()`. This only remaps the framework's own spans. Pipecat must also be installed as `pipecat-ai[tracing]` and run with `PipelineTask(..., enable_tracing=True)` (plus `enable_turn_tracking=True` for turn spans).

Docs: https://docs.futureagi.com/docs/sdk/tracing/register and https://docs.futureagi.com/docs/sdk/tracing/context-helpers
