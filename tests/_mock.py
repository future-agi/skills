"""Helpers for tests that run a skill's own code: a mock API on localhost, and the code blocks of a skill file."""

import json
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

SKILLS = Path(__file__).resolve().parent.parent / "skills"


def block(path: str, language: str, holds: str) -> str:
    """The one code block of a skill file that holds a text, exactly as an agent would copy it."""
    found = [b for b in re.findall(rf"```{language}\n(.*?)```", (SKILLS / path).read_text(), re.S) if holds in b]
    assert len(found) == 1, f"{path}: {len(found)} {language} blocks hold {holds!r}"
    return found[0]


class Mock:
    """answer(method, path, query, body) returns (status, JSON). Every request is kept in .log with its headers."""

    def __init__(self, answer):
        log = self.log = []

        class Handler(BaseHTTPRequestHandler):
            def handle_any(self):
                url, size = urlsplit(self.path), int(self.headers.get("content-length") or 0)
                body = json.loads(self.rfile.read(size)) if size else None
                query = dict(parse_qsl(url.query))
                log.append({"method": self.command, "path": url.path, "query": query, "body": body, "headers": {k.lower(): v for k, v in self.headers.items()}})
                status, reply = answer(self.command, url.path, query, body)
                data = json.dumps(reply).encode()
                self.send_response(status)
                self.send_header("content-type", "application/json")
                self.send_header("content-length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = handle_any

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def sent(self, method: str, path: str) -> list[dict]:
        return [r for r in self.log if r["method"] == method and r["path"] == path]
