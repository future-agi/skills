"""Dual-write: OTEL_EXPORTER_OTLP_TRACES_HEADERS reaches every OTLP exporter; explicit headers stay on one.

Runs offline against two local HTTP receivers. Environment: `pip install opentelemetry-sdk opentelemetry-exporter-otlp-proto-http`.
"""

import http.server
import os
import subprocess
import sys
import threading
import time

from _check import check, done

CHILD = r"""
import os, sys, time
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
mode, old, fi = sys.argv[1], sys.argv[2], sys.argv[3]
tp = TracerProvider()
tp.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=old)))
kw = {} if mode == "env" else {"headers": {"X-Api-Key": "dummy", "X-Secret-Key": "dummy"}}
tp.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=fi, **kw)))
with tp.get_tracer("t").start_as_current_span("s"):
    pass
tp.force_flush()
"""


def receiver(seen, name):
    class H(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length", 0)))
            seen.setdefault(name, []).append("x-api-key" in {k.lower() for k in self.headers.keys()})
            self.send_response(200)
            self.end_headers()

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{srv.server_address[1]}/v1/traces"


for mode in ("env", "explicit"):
    seen = {}
    old, fi = receiver(seen, "old"), receiver(seen, "fi")
    env = dict(os.environ)
    env.pop("OTEL_EXPORTER_OTLP_TRACES_HEADERS", None)
    env.pop("OTEL_EXPORTER_OTLP_HEADERS", None)
    if mode == "env":
        env["OTEL_EXPORTER_OTLP_TRACES_HEADERS"] = "X-Api-Key=dummy,X-Secret-Key=dummy"
    subprocess.run([sys.executable, "-c", CHILD, mode, old, fi], env=env, check=True)
    time.sleep(0.3)
    if mode == "env":
        check("env-var headers reach the other vendor's exporter", any(seen.get("old", [])), seen)
    else:
        check("explicit headers stay on the Future AGI exporter", not any(seen.get("old", [])) and any(seen.get("fi", [])), seen)

done()
