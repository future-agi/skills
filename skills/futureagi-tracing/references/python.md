---
name: futureagi-tracing-python
description: Python traceAI setup - register(), instrumentors, FITracer spans and decorators, context helpers, masking with TraceConfig, and flushing (verified against fi-instrumentation-otel 1.1.0).
---

# Python tracing setup

Install the core plus one package per framework (see [python-frameworks.md](python-frameworks.md)):

```bash
pip install "fi-instrumentation-otel>=1.1.0" traceAI-openai     # gRPC transport: fi-instrumentation-otel[grpc]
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
- `verbose=True`, which prints a banner, so pass `False` for stdio servers
- `transport=Transport.HTTP` (`from fi_instrumentation import Transport`, **not** from `fi_types`)
- `semantic_convention`
- the 1.1.0 tuning options `max_queue_size`, `schedule_delay_millis`, `max_export_batch_size`, `export_timeout_millis`, `span_exporter`, `timeout`, `sampler` and `span_limits`

Environment:

- `FI_API_KEY` and `FI_SECRET_KEY` (both required)
- `FI_BASE_URL` (default `https://api.futureagi.com`; HTTP export goes to `{FI_BASE_URL}/tracer/v1/traces`, and any path you add is replaced)
- `FI_GRPC_URL` (default `https://grpc.futureagi.com`)
- `FI_PROJECT_NAME`

Where to put it: the app's entry point (`main.py`, the ASGI/WSGI factory, the worker bootstrap), executed once per process. With pre-fork servers (gunicorn, uWSGI, Celery), register in the post-fork or worker-init hook so each worker has its own exporter.

## Context: sessions, users, metadata, tags, prompt version

```python
from fi_instrumentation import using_attributes, using_session, using_user, using_metadata, using_tags

with using_attributes(session_id=conv.id, user_id=user.id,
                      metadata={"route": "refunds", "tier": user.plan}, tags=["prod"]):
    reply = agent.run(message)
```

- Each helper works with `with` and `async with`. The decorator form works on plain functions, and since `fi-instrumentation-otel` 1.3.2 on `async def` and async generators. Below 1.3.2 those silently lose the context, and a decorated sync generator still does (as of 1.5.2): use `with` or `async with` inside the function. They set `session.id` (and `gen_ai.conversation.id`), `user.id`, `metadata` and `tag.tags`.
- `using_attributes(prompt_template=, prompt_template_label=, prompt_template_version=, prompt_template_variables=)`, or `using_prompt_template(template=, label=, version=, variables=)`, links spans to a managed prompt.
- They reach **FITracer spans and instrumentors built on FITracer** (OpenAI, Anthropic, LangChain and most others). Integrations that use a raw OpenTelemetry tracer don't pick them up, including the current Pydantic AI and vector-store instrumentors. Set those attributes explicitly there, and verify them in a real trace.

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
- Decorators support plain and `async def` functions only. For generators, open the span inside the function body instead.
- There's no `@tracer.llm`. Model calls should come from an instrumentor.

## Masking

Pass `TraceConfig(hide_inputs=..., hide_outputs=..., hide_input_messages=..., hide_output_messages=..., hide_input_images=..., hide_input_text=..., hide_output_text=..., hide_embedding_vectors=..., hide_llm_invocation_parameters=..., base64_image_max_length=..., pii_redaction=...)` to FITracer-based instrumentors: `Instrumentor().instrument(tracer_provider=tp, config=cfg)`. Or set `FI_HIDE_*` and `FI_PII_REDACTION=true` (only the strings `"true"` and `"false"` are parsed).

- **Not every integration honors this.** The current Pydantic AI and AutoGen instrumentors export prompt content through a raw tracer, ignoring `config`. Redact before the call, or don't enable them on sensitive paths.
- Depending on the option, a hidden attribute is either **omitted** or replaced with `__REDACTED__`. PII redaction swaps in entity tokens such as `<EMAIL_ADDRESS>`.
- Always check the exported attributes in a real trace.

## Flush and shutdown

- Servers: `register()` installs atexit and SIGINT/SIGTERM handlers that flush and then call `sys.exit(0)`. If the app has its own signal handling, make sure it still exits cleanly.
- Scripts, notebooks, serverless, CLIs: call `trace_provider.force_flush()` before returning, or use `batch=False` for simple processing.
- `instrument()` runs once per process. A second call warns and does nothing. A library version the instrumentor doesn't support logs an error and leaves the library uninstrumented, so check the logs.

## Framework notes

- **OpenAI**: patches the client class, so clients created before `instrument()` are still traced.
- **OpenAI streaming**: without `stream_options={"include_usage": True}` in the request, the span has no tokens, so no cost. That changes the app's request and adds a last chunk with empty `choices`, so ask first.
- **Anthropic**: `traceAI-anthropic` 0.1.14 records only `messages.create()`, with or without `stream=True`. `messages.stream()`, `messages.parse()` and `beta.messages` leave no span and no warning. With `anthropic` 1.14 or later, `Anthropic(open_telemetry={"tracer_provider": trace_provider})` fills the gap with the SDK's own spans, and `create()` is still recorded once. Those spans have model and tokens, but no span kind, session, user, input or output.
- **LiteLLM**: instrument **before** `from litellm import completion`, or call `litellm.completion(...)`.
- **LangChain and LangGraph**: `LangChainInstrumentor` covers both. Don't also add the OpenAI instrumentor for the same calls: each call then leaves two spans with the same tokens, so sums double. The model names can differ (`gpt-4o-mini` and `gpt-4o-mini-2024-07-18`), which hides it.
- **OpenAI Agents SDK**: by default it replaces the SDK's own trace processors (`exclusive_processor=True`).
- **Agno and BeeAI**: install `traceai-agno[agno]` / `traceai-beeai[beeai]`, which pull in the OpenInference bridges, and call `configure_*_tracing(tracer_provider=tp)` before importing the framework. Without the bridge they silently do nothing.
- **Strands**: `configure_strands_tracing(tracer_provider=tp)` hooks Strands' native `StrandsTelemetry`; there's no OpenInference dependency.
- **LiveKit and Pipecat**: call `register(..., set_global_tracer_provider=True)`, then `enable_fi_attribute_mapping()`. This only remaps the framework's own spans. Pipecat must also be installed as `pipecat-ai[tracing]` and run with `PipelineTask(..., enable_tracing=True)` (plus `enable_turn_tracking=True` for turn spans).

Docs: https://docs.futureagi.com/docs/sdk/tracing/register and https://docs.futureagi.com/docs/sdk/tracing/context-helpers
