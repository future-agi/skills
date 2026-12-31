"""Smoke tests for claims about futureagi (fi.prompt, fi.queues), fi-instrumentation-otel and traceAI-openai.

Runs offline with dummy credentials and an in-memory span exporter.
Environment: `pip install futureagi fi-instrumentation-otel traceAI-openai openai`
(no agent-learning-kit: the skills say the two `fi` distributions must not share an environment).
"""

import inspect
import os
import warnings

warnings.filterwarnings("ignore")
os.environ.setdefault("FI_API_KEY", "test-key")
os.environ.setdefault("FI_SECRET_KEY", "test-secret")

from _check import check, done, params  # noqa: E402

# --- fi.prompt ---------------------------------------------------------------------
from fi.prompt import ModelConfig, Prompt, PromptTemplate, SystemMessage, UserMessage  # noqa: E402,F401

check("get_template_by_name(name, label, version)", {"name", "label", "version"} <= params(Prompt.get_template_by_name))
for m in ["compile", "create", "save_current_draft", "commit_current_version", "create_new_version",
          "assign_label", "remove_label", "set_default_version", "list_template_versions"]:
    check(f"Prompt.{m}", hasattr(Prompt, m))
check("commit_current_version(message, set_default, label)",
      {"message", "set_default", "label"} <= params(Prompt.commit_current_version))
check("SDK no longer runs prompts", not hasattr(Prompt, "run"))

from fi.prompt.cache import DEFAULT_TTL_SEC  # noqa: E402

check("prompt cache TTL is 5 minutes", DEFAULT_TTL_SEC == 300, DEFAULT_TTL_SEC)

# --- fi.queues ---------------------------------------------------------------------
from fi.queues import AnnotationQueue  # noqa: E402

for m in ["create", "create_label", "add_label", "add_items", "get_agreement", "export_to_dataset", "submit_annotations"]:
    check(f"AnnotationQueue.{m}", hasattr(AnnotationQueue, m))

# --- fi_instrumentation --------------------------------------------------------------
import fi_instrumentation as fi_inst  # noqa: E402
from fi_instrumentation import FITracer, TraceConfig, Transport, register, using_attributes  # noqa: E402,F401
from fi_instrumentation.fi_types import FiSpanKindValues, ProjectType  # noqa: E402

sig = inspect.signature(register)
check("register project_type defaults to EXPERIMENT", sig.parameters["project_type"].default == ProjectType.EXPERIMENT)
check("register does not set global provider by default", sig.parameters["set_global_tracer_provider"].default is False)
check("register batch=True, verbose=True", sig.parameters["batch"].default is True and sig.parameters["verbose"].default is True)
check("register 1.1.0 tuning params", {"span_exporter", "sampler", "span_limits", "timeout", "max_queue_size"} <= set(sig.parameters))
try:
    from fi_instrumentation.fi_types import Transport as _T  # noqa: F401
    check("Transport is NOT importable from fi_types (docs say it is)", False)
except ImportError:
    check("Transport is NOT importable from fi_types (docs say it is)", True)
check("using_attributes kwargs", {"session_id", "user_id", "metadata", "tags", "prompt_template",
                                  "prompt_template_label", "prompt_template_version",
                                  "prompt_template_variables"} <= params(using_attributes.__init__))
for helper in ["using_session", "using_user", "using_metadata", "using_tags", "using_prompt_template", "suppress_tracing"]:
    check(f"fi_instrumentation.{helper}", hasattr(fi_inst, helper))
for kind in ["TOOL", "CHAIN", "LLM", "RETRIEVER", "EMBEDDING", "AGENT", "RERANKER", "GUARDRAIL", "EVALUATOR"]:
    check(f"FiSpanKindValues.{kind}", hasattr(FiSpanKindValues, kind))
check("TraceConfig masking fields", {"hide_inputs", "hide_outputs", "hide_input_messages", "hide_output_messages",
                                     "pii_redaction"} <= params(TraceConfig.__init__) | set(getattr(TraceConfig, "__dataclass_fields__", {})))

# Context helpers: `async with` and, since 1.3.2, the decorator on async functions keep context.
# The decorator on a sync generator still loses it.
import asyncio  # noqa: E402
from fi_instrumentation import get_attributes_from_context, using_session  # noqa: E402


async def _with_block():
    async with using_session("s-async"):
        return dict(get_attributes_from_context()).get("session.id")


@using_session("s-deco")
async def _decorated():
    return dict(get_attributes_from_context()).get("session.id")


@using_session("s-deco")
async def _decorated_async_generator():
    yield dict(get_attributes_from_context()).get("session.id")


@using_session("s-deco")
def _decorated_generator():
    yield dict(get_attributes_from_context()).get("session.id")


async def _collect(generator):
    return [item async for item in generator]


check("async with using_session keeps context", asyncio.run(_with_block()) == "s-async")
check("decorator on async def keeps context (1.3.2+)", asyncio.run(_decorated()) == "s-deco")
check("decorator on async generator keeps context (1.3.2+)",
      asyncio.run(_collect(_decorated_async_generator())) == ["s-deco"])
check("decorator on sync generator loses context (documented)", list(_decorated_generator()) == [None])

# Self-hosted split: the tracer can take an explicit collector endpoint.
from fi_instrumentation import HTTPSpanExporter  # noqa: E402

exp = HTTPSpanExporter(endpoint="http://localhost:4318/tracer/v1/traces")
check("HTTPSpanExporter honors explicit endpoint", getattr(exp, "_endpoint", None) == "http://localhost:4318/tracer/v1/traces",
      getattr(exp, "_endpoint", None))

# --- the silent span drop: instrumentors need tracer_provider= ------------------------
import httpx  # noqa: E402
from openai import OpenAI  # noqa: E402
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter  # noqa: E402
from traceai_openai import OpenAIInstrumentor  # noqa: E402

COMPLETION = {
    "id": "chatcmpl-1", "object": "chat.completion", "created": 0, "model": "gpt-4o-mini",
    "choices": [{"index": 0, "message": {"role": "assistant", "content": "pong"}, "finish_reason": "stop"}],
    "usage": {"prompt_tokens": 3, "completion_tokens": 1, "total_tokens": 4},
}
client = OpenAI(api_key="sk-test", base_url="https://example.invalid/v1",
                http_client=httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200, json=COMPLETION))))


def call() -> None:
    client.chat.completions.create(model="gpt-4o-mini", messages=[{"role": "user", "content": "ping"}])


exporter = InMemorySpanExporter()
provider = register(project_type=ProjectType.OBSERVE, project_name="skills-smoke", batch=False,
                    verbose=False, span_exporter=exporter)

OpenAIInstrumentor().instrument()  # no tracer_provider: the mistake the tracing skill warns about
call()
provider.force_flush()
check("instrument() without tracer_provider captures zero spans", len(exporter.get_finished_spans()) == 0,
      len(exporter.get_finished_spans()))
OpenAIInstrumentor().uninstrument()

OpenAIInstrumentor().instrument(tracer_provider=provider)
with using_attributes(session_id="s-1", user_id="u-1"):
    call()
provider.force_flush()
spans = exporter.get_finished_spans()
check("instrument(tracer_provider=...) captures the call", len(spans) >= 1, len(spans))
if spans:
    attrs = dict(spans[-1].attributes or {})
    check("session.id and user.id reach instrumentor spans", attrs.get("session.id") == "s-1" and attrs.get("user.id") == "u-1",
          {k: v for k, v in attrs.items() if k in ("session.id", "user.id")})
    check("span kind key is gen_ai.span.kind", "gen_ai.span.kind" in attrs, sorted(attrs)[:12])
OpenAIInstrumentor().uninstrument()

done()
