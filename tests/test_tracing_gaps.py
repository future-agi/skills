"""Offline tests for what traceAI records of each kind of call: once, twice, without tokens, or only after a close.

A mock HTTP server on 127.0.0.1 answers as OpenAI and Anthropic; spans stay in memory.
Environment: `pip install fi-instrumentation-otel traceAI-openai traceAI-anthropic traceAI-langchain openai anthropic
langchain-openai`
"""

import json
import os
import threading
import warnings
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

warnings.filterwarnings("ignore")
for name in [n for n in os.environ if n.startswith(("FI_", "OTEL_", "ANTHROPIC_", "OPENAI_", "LANGSMITH_", "LANGCHAIN_"))
             or n.lower() in ("http_proxy", "https_proxy", "all_proxy")]:
    del os.environ[name]
os.environ.update(FI_API_KEY="test-key", FI_SECRET_KEY="test-secret", FI_BASE_URL="http://127.0.0.1:9")

from _check import check, done  # noqa: E402

ALIAS, SNAPSHOT = "gpt-4o-mini", "gpt-4o-mini-2024-07-18"  # asked for, and answered with
CLAUDE = "claude-sonnet-4-5"
requests: list[str] = []


def sse(events, named=False) -> bytes:
    lines = [(f"event: {e['type']}\n" if named else "") + f"data: {json.dumps(e)}\n\n" for e in events]
    return ("".join(lines) + ("" if named else "data: [DONE]\n\n")).encode()


def openai_reply(body: dict) -> bytes:
    base = {"id": "chatcmpl-1", "created": 0, "model": SNAPSHOT}
    usage = {"prompt_tokens": 3, "completion_tokens": 1, "total_tokens": 4}
    if not body.get("stream"):
        return json.dumps({**base, "object": "chat.completion", "usage": usage, "choices": [
            {"index": 0, "message": {"role": "assistant", "content": "pong"}, "finish_reason": "stop"}]}).encode()
    base["object"] = "chat.completion.chunk"
    chunks = [{**base, "choices": [{"index": 0, "delta": {"role": "assistant", "content": "pong"}, "finish_reason": None}]},
              {**base, "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}]}]
    if (body.get("stream_options") or {}).get("include_usage"):  # as the real API: usage only on request
        chunks.append({**base, "choices": [], "usage": usage})
    return sse(chunks)


def anthropic_reply(body: dict) -> bytes:
    text = '{"answer": "pong"}'
    message = {"id": "msg_1", "type": "message", "role": "assistant", "model": CLAUDE, "content": [],
               "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 3, "output_tokens": 1}}
    if not body.get("stream"):
        return json.dumps({**message, "content": [{"type": "text", "text": text}], "stop_reason": "end_turn"}).encode()
    return sse([
        {"type": "message_start", "message": message},
        {"type": "content_block_start", "index": 0, "content_block": {"type": "text", "text": ""}},
        {"type": "content_block_delta", "index": 0, "delta": {"type": "text_delta", "text": text}},
        {"type": "content_block_stop", "index": 0},
        {"type": "message_delta", "delta": {"stop_reason": "end_turn", "stop_sequence": None}, "usage": {"output_tokens": 5}},
        {"type": "message_stop"},
    ], named=True)


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        requests.append(self.path)
        data = anthropic_reply(body) if "/messages" in self.path else openai_reply(body)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream" if body.get("stream") else "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
threading.Thread(target=server.serve_forever, daemon=True).start()
URL = f"http://127.0.0.1:{server.server_port}"

from anthropic import Anthropic  # noqa: E402
from fi_instrumentation import register, using_session  # noqa: E402
from fi_instrumentation.fi_types import ProjectType  # noqa: E402
from langchain_openai import ChatOpenAI  # noqa: E402
from openai import OpenAI  # noqa: E402
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter  # noqa: E402
from pydantic import BaseModel  # noqa: E402
from traceai_anthropic import AnthropicInstrumentor  # noqa: E402
from traceai_langchain import LangChainInstrumentor  # noqa: E402
from traceai_openai import OpenAIInstrumentor  # noqa: E402

exporter = InMemorySpanExporter()
provider = register(project_type=ProjectType.OBSERVE, project_name="skills-gaps", batch=False,
                    verbose=False, span_exporter=exporter)


def spans_of(call) -> tuple[list[dict], int]:
    """Attributes of the spans that `call` leaves, and the number of HTTP requests it made."""
    exporter.clear()
    before = len(requests)
    call()
    provider.force_flush()
    return [{"name": s.name, **(s.attributes or {})} for s in exporter.get_finished_spans()], len(requests) - before


def tokens(span: dict) -> dict:
    return {k: v for k, v in span.items() if k.startswith("gen_ai.usage.")}


# --- Anthropic: every way to call Messages leaves one complete span (0.1.15 and later) -----
class Answer(BaseModel):
    answer: str


def anthropic_calls(client: Anthropic) -> dict:
    args = {"model": CLAUDE, "max_tokens": 16, "messages": [{"role": "user", "content": "ping"}]}

    def stream(messages):
        with messages.stream(**args) as s:
            s.get_final_message()

    return {
        "messages.create()": lambda: client.messages.create(**args),
        "messages.create(stream=True)": lambda: list(client.messages.create(stream=True, **args)),
        "messages.stream()": lambda: stream(client.messages),
        "messages.parse()": lambda: client.messages.parse(output_format=Answer, **args),
        "beta.messages.create()": lambda: client.beta.messages.create(**args),
        "beta.messages.stream()": lambda: stream(client.beta.messages),
        "beta.messages.parse()": lambda: client.beta.messages.parse(output_format=Answer, **args),
    }


AnthropicInstrumentor().instrument(tracer_provider=provider)
clients = {
    "anthropic": Anthropic(api_key="test", base_url=URL),
    # The workaround for 0.1.14 and older sends the SDK's own spans to the same provider. It must not double a call.
    "anthropic with open_telemetry": Anthropic(api_key="test", base_url=URL, open_telemetry={"tracer_provider": provider}),
}
with using_session("s-1"):
    for client_name, client in clients.items():
        for name, call in anthropic_calls(client).items():
            spans, sent = spans_of(call)
            check(f"{client_name}, {name}: 1 request, 1 span", (sent, len(spans)) == (1, 1), (sent, spans))
            span = spans[0] if spans else {}
            check(f"{client_name}, {name}: model, tokens, span kind and session",
                  span.get("gen_ai.request.model") == CLAUDE and span.get("gen_ai.usage.input_tokens") == 3
                  and span.get("gen_ai.span.kind") == "LLM" and span.get("session.id") == "s-1", span)
            check(f"{client_name}, {name}: input and output",
                  "ping" in str(span.get("input.value")) and "pong" in str(span.get("output.value")), span)
AnthropicInstrumentor().uninstrument()

# --- LangChain plus OpenAI: one call, two spans, two model names -------------------------
chat = ChatOpenAI(model=ALIAS, api_key="test", base_url=f"{URL}/v1")
LangChainInstrumentor().instrument(tracer_provider=provider)
spans, sent = spans_of(lambda: chat.invoke("ping"))
check("LangChain instrumentor alone: one span", (sent, len(spans)) == (1, 1), (sent, spans))

OpenAIInstrumentor().instrument(tracer_provider=provider)
spans, sent = spans_of(lambda: chat.invoke("ping"))
check("LangChain and OpenAI instrumentors: one request, two spans", (sent, len(spans)) == (1, 2), (sent, spans))
check("the two spans carry different model names",
      {s["name"]: s.get("gen_ai.request.model") for s in spans} == {"ChatOpenAI": ALIAS, "ChatCompletion": SNAPSHOT}, spans)
check("both spans carry the tokens, so a sum is double", [s.get("gen_ai.usage.total_tokens") for s in spans] == [4, 4], spans)
LangChainInstrumentor().uninstrument()

# --- OpenAI streaming: tokens only with include_usage --------------------------------------
client = OpenAI(api_key="test", base_url=f"{URL}/v1")
for options in ({}, {"stream_options": {"include_usage": True}}):
    spans, _ = spans_of(lambda: list(client.chat.completions.create(
        model=ALIAS, messages=[{"role": "user", "content": "ping"}], stream=True, **options)))
    check(f"OpenAI stream with {options or 'no stream_options'}: one span, tokens {'recorded' if options else 'missing'}",
          len(spans) == 1 and bool(tokens(spans[0])) == bool(options), spans)

# A stream that the app leaves early: no span until it is closed.
left = client.chat.completions.create(model=ALIAS, messages=[{"role": "user", "content": "ping"}], stream=True)
spans, _ = spans_of(lambda: next(left))
check("OpenAI stream left early: no span yet", not spans, spans)
spans, _ = spans_of(left.close)
check("OpenAI stream closed early: one span", len(spans) == 1, spans)
OpenAIInstrumentor().uninstrument()

server.shutdown()
done()
