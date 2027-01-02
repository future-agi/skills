"""Smoke tests for claims about futureagi (fi.prompt, fi.queues), fi-instrumentation-otel and traceAI-openai.

Runs offline with dummy credentials, an in-memory span exporter and a collector on 127.0.0.1.
Environment: `pip install futureagi fi-instrumentation-otel traceAI-openai openai`
(no agent-learning-kit: the skills say the two `fi` distributions must not share an environment).
"""

import contextlib
import inspect
import io
import os
import signal
import threading
import warnings
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

warnings.filterwarnings("ignore")
for name in ("FI_BASE_URL", "FI_TRACES_URL"):
    os.environ.pop(name, None)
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
check("register(trace_config=) (1.5.3+)", "trace_config" in sig.parameters)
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

# Context helpers: `async with` and the decorator keep context. The decorator needs 1.3.2 on async
# functions and async generators, and 1.5.3 on sync generators.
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
check("decorator on sync generator keeps context (1.5.3+)", list(_decorated_generator()) == ["s-deco"])

# --- register(): banner and signal handlers --------------------------------------------
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter  # noqa: E402

handler, out, err = signal.getsignal(signal.SIGTERM), io.StringIO(), io.StringIO()
with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
    register(project_type=ProjectType.OBSERVE, project_name="skills-banner", batch=False, span_exporter=InMemorySpanExporter())
check("the banner goes to stderr, not stdout (1.5.3+)", not out.getvalue() and "skills-banner" in err.getvalue(),
      (out.getvalue(), err.getvalue()))
check("register() leaves the SIGTERM handler alone (1.2.2+)", signal.getsignal(signal.SIGTERM) == handler)

# --- self-hosted: which address gets the keys, and what hide settings cover ------------
from fi_instrumentation import HTTPSpanExporter  # noqa: E402

received: list[tuple[str, dict, bytes]] = []


class Collector(BaseHTTPRequestHandler):
    def do_POST(self):
        received.append((self.path, {k.lower(): v for k, v in self.headers.items()},
                         self.rfile.read(int(self.headers["content-length"]))))
        self.send_response(200)
        self.send_header("content-type", "application/x-protobuf")
        self.send_header("content-length", "0")
        self.end_headers()

    def log_message(self, *args):
        pass


collector = ThreadingHTTPServer(("127.0.0.1", 0), Collector)
threading.Thread(target=collector.serve_forever, daemon=True).start()
ORIGIN = f"http://127.0.0.1:{collector.server_port}"


def exported(**options) -> tuple[str, dict, bytes]:
    """Path, headers and body of the request that one span of a plain OpenTelemetry tracer leaves."""
    received.clear()
    tracer_provider = register(project_type=ProjectType.OBSERVE, project_name="skills-export", batch=False, verbose=False, **options)
    tracer_provider.get_tracer("app").start_span("raw-span", attributes={"gen_ai.input.messages": "PRIVATE-WORDS me@example.com"}).end()
    tracer_provider.force_flush()
    return received[0] if received else ("", {}, b"")


path, headers, body = exported(span_exporter=HTTPSpanExporter(endpoint=f"{ORIGIN}/tracer/v1/traces"))
check("explicit HTTPSpanExporter endpoint: the span arrives", path == "/tracer/v1/traces" and b"raw-span" in body, (path, body))
check("explicit HTTPSpanExporter endpoint: no keys are sent (1.5.1+)", "x-api-key" not in headers, sorted(headers))
os.environ["FI_TRACES_URL"] = ORIGIN
path, headers, body = exported()
check("FI_TRACES_URL: the span arrives (1.5.0+)", path == "/tracer/v1/traces" and b"raw-span" in body, (path, body))
check("FI_TRACES_URL: the keys are sent", headers.get("x-api-key") == os.environ["FI_API_KEY"], sorted(headers))
check("without hide settings the text of a plain span is sent", b"PRIVATE-WORDS" in body, body)
_, _, body = exported(trace_config=TraceConfig(hide_inputs=True))
check("register(trace_config=) hides the text of a plain span (1.5.3+)", b"raw-span" in body and b"PRIVATE-WORDS" not in body, body)
_, _, body = exported(trace_config=TraceConfig(pii_redaction=True))
check("PII redaction does not reach a plain span (update the masking text if this fails)", b"me@example.com" in body, body)
del os.environ["FI_TRACES_URL"]

# --- the silent span drop: instrumentors need tracer_provider= ------------------------
import httpx  # noqa: E402
from openai import OpenAI  # noqa: E402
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

# --- FITracer decorators on a generator (1.3.2 and later) -------------------------------
@FITracer(provider.get_tracer("app")).chain
def numbers():
    yield "one"
    yield "two"


exporter.clear()
list(numbers())
provider.force_flush()
spans = exporter.get_finished_spans()
check("@tracer.chain on a generator: one span", [s.name for s in spans] == ["numbers"], [s.name for s in spans])
check("its output is the last item only", bool(spans) and (spans[0].attributes or {}).get("output.value") == "two", spans)

done()
