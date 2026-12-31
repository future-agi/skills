#!/usr/bin/env python3
"""Read an MCP server's tool list, check it for free, or make one call. Standard library only.

    python3 mcp_tools.py list  --server mcp.json --out tools.json
    python3 mcp_tools.py check tools.json              # exit 1 when a tool has a defect that costs accuracy
    python3 mcp_tools.py check tools.json --against main-tools.json    # exit 1 only for defects that main does not have
    python3 mcp_tools.py call  --server mcp.json list_orders '{"status": "returned"}'

mcp.json is the usual client file: {"mcpServers": {"shop": {"command": ..., "args": [...], "env": {...}}}} or
{"mcpServers": {"shop": {"type": "http", "url": ..., "headers": {"X-Api-Key": "${SHOP_KEY}"}}}}.
${NAME} is read from the environment, {here} is the folder of mcp.json, {world} is a throwaway copy of the --world folder, so a
call cannot change the seeded data. The agents run in another folder, so a relative path does not work.
"""

import argparse
import collections
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import urllib.error
import urllib.request

PROTOCOL = "2025-06-18"
CODEX_SCHEMA_BYTES = 5000  # above this Codex drops every input description of the tool
CLAUDE_DESCRIPTION_CHARS = 4096  # Claude Code cuts longer text of a tool that loads at the start
CODEX_FIRST_LINE_CHARS = 250  # all that Codex shows of a server before the model searches for a tool
PAGING = {"page", "page_size", "page_number", "limit", "offset", "cursor"}  # clear without a description
VERBS = set("get list find search create update delete remove set add run start stop show read write make test check fetch by for from the all and".split())


def fill(value, world=None):
    """Replace {world} and ${NAME} in every string of a config."""
    if isinstance(value, dict):
        return {k: fill(v, world) for k, v in value.items()}
    if isinstance(value, list):
        return [fill(v, world) for v in value]
    if not isinstance(value, str):
        return value

    def from_env(match):
        found = os.environ.get(match[1], match[3])
        if found is None:
            sys.exit(f"environment variable {match[1]} is not set (needed by the server config)")
        return found

    return re.sub(r"\$\{(\w+)(:-([^}]*))?\}", from_env, value.replace("{world}", str(world or "")))


def load_server(path):
    servers = json.load(open(path))["mcpServers"]
    if len(servers) != 1:
        sys.exit(f"{path}: name exactly one server, found {len(servers)}")
    name, config = next(iter(servers.items()))
    config = json.loads(json.dumps(config).replace("{here}", os.path.dirname(os.path.abspath(path))))
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        sys.exit(f"{path}: use only letters, digits, - and _ in the server name")
    return name, config


class Client:
    def __init__(self, config, world=None, timeout=90):
        self.config, self.timeout, self.count, self.session = fill(config, world), timeout, 0, None
        self.process = None
        if "command" in self.config:
            self.process = subprocess.Popen(
                [self.config["command"], *self.config.get("args", [])], env={**os.environ, **self.config.get("env", {})},
                cwd=self.config.get("cwd"), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        self.hello = self.request("initialize", {"protocolVersion": PROTOCOL, "capabilities": {}, "clientInfo": {"name": "mcp-testing", "version": "1"}})
        self.send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def send(self, message):
        if self.process:
            self.process.stdin.write(json.dumps(message) + "\n")
            self.process.stdin.flush()
            if "id" not in message:
                return None
            timer = threading.Timer(self.timeout, self.process.kill)
            timer.start()
            try:
                for line in self.process.stdout:
                    if line.strip().startswith("{"):
                        answer = json.loads(line)
                        if answer.get("id") == message["id"] and "method" not in answer:
                            return answer
            finally:
                timer.cancel()
            raise RuntimeError(f"the server closed its output or gave no answer in {self.timeout} seconds; run its command by hand to see why")
        headers = {"content-type": "application/json", "accept": "application/json, text/event-stream", **self.config.get("headers", {})}
        if "id" not in message or message["method"] != "initialize":
            headers["mcp-protocol-version"] = PROTOCOL
        if self.session:
            headers["mcp-session-id"] = self.session
        request = urllib.request.Request(self.config["url"], data=json.dumps(message).encode(), headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as reply:
                self.session = reply.headers.get("mcp-session-id") or self.session
                text = reply.read().decode()
        except urllib.error.HTTPError as exc:
            if "id" not in message:
                return None
            raise RuntimeError(f"HTTP {exc.code}: {exc.read()[:300].decode('utf-8', 'replace')}") from exc
        if "id" not in message:
            return None
        blocks = [text] if text.lstrip().startswith("{") else [
            "\n".join(l[5:].lstrip() for l in event.splitlines() if l.startswith("data:")) for event in re.split(r"\r?\n\r?\n", text)]
        for block in blocks:
            if block.strip():
                answer = json.loads(block)
                if answer.get("id") == message["id"]:
                    return answer
        raise RuntimeError("no answer in the event stream")

    def request(self, method, params=None):
        self.count += 1
        answer = self.send({"jsonrpc": "2.0", "id": self.count, "method": method, "params": params or {}})
        if "error" in answer:
            raise RuntimeError(f"{method}: {answer['error'].get('message')}")
        return answer["result"]

    def tools(self):
        found, cursor = [], None
        while True:
            page = self.request("tools/list", {"cursor": cursor} if cursor else {})
            found += page["tools"]
            cursor = page.get("nextCursor")
            if not cursor:
                return found

    def close(self):
        if self.process:
            self.process.stdin.close()
            self.process.terminate()


def connect(server_file, world=None):
    name, config = load_server(server_file)
    try:
        return name, Client(config, world)
    except (OSError, RuntimeError, ValueError) as exc:
        sys.exit(f"no connection to the server {name}: {exc}")


def read_list(server_file, world=None):
    name, client = connect(server_file, world)
    try:
        return {"server": name, "instructions": client.hello.get("instructions") or "", "tools": client.tools()}
    finally:
        client.close()


def bare_inputs(schema, prefix="", depth=0):
    """Every input, nested ones too, that has no description."""
    bare = []
    if not isinstance(schema, dict) or depth > 6:
        return bare
    for name, field in (schema.get("properties") or {}).items():
        if isinstance(field, dict):
            if not field.get("description") and name not in PAGING:
                bare.append(prefix + name)
            bare += bare_inputs(field, f"{prefix}{name}.", depth + 1)
    for part in (schema.get("items"), *(schema.get("$defs") or {}).values(), *(o for key in ("anyOf", "oneOf", "allOf") for o in schema.get(key) or [])):
        bare += bare_inputs(part, prefix, depth + 1)
    return list(dict.fromkeys(bare))


def problems(tool):
    """What is wrong, as {key: text}. A key stays the same when only a number in the text changes."""
    schema, text, found = tool.get("inputSchema") or {}, (tool.get("description") or "").strip(), {}
    size = len(json.dumps(schema, separators=(",", ":"), ensure_ascii=False).encode())
    nouns = [w.lower() for w in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])", tool["name"]) if len(w) > 2 and w.lower() not in VERBS]
    if len(text) < 40:
        found["short"] = f"description has {len(text)} characters: say what it does, what comes back and when to use a neighbour instead"
    if len(text) > CLAUDE_DESCRIPTION_CHARS:
        found["long"] = f"description has {len(text)} characters: Claude Code may cut it at {CLAUDE_DESCRIPTION_CHARS}"
    if nouns and not any(noun[:4] in text.lower() for noun in nouns):
        found["words"] = f"the description has no word of the name ({', '.join(nouns)}): a client that searches descriptions does not find the tool"
    if size > CODEX_SCHEMA_BYTES:
        found["schema"] = f"input schema has {size} bytes: above {CODEX_SCHEMA_BYTES} Codex removes all input descriptions"
    if (tool.get("annotations") or {}).get("readOnlyHint") is None:
        found["hint"] = "no readOnlyHint: clients treat the tool as one that writes"
    return {**found, **{f"input {name}": "no description for" for name in bare_inputs(schema)}}


def defects(listed):
    found = {(t["name"], key): text for t in listed["tools"] for key, text in problems(t).items()}
    lines = (listed.get("instructions") or "").strip().splitlines()
    if not lines:
        found["(server)", "instructions"] = "no instructions: until it searches, a Codex model sees the server's name and nothing else"
    elif len(lines[0]) > CODEX_FIRST_LINE_CHARS:
        found["(server)", "first line"] = f"the first line of the instructions has {len(lines[0])} characters: Codex shows {CODEX_FIRST_LINE_CHARS}"
    if len("\n".join(lines)) > CLAUDE_DESCRIPTION_CHARS:
        found["(server)", "instructions long"] = f"the instructions are longer than {CLAUDE_DESCRIPTION_CHARS} characters: Claude Code cuts them"
    return found


def report(listed, older=None):
    found, known = defects(listed), defects(older) if older else {}
    new = {key: text for key, text in found.items() if key not in known}
    for name in dict.fromkeys(name for name, _ in new):
        mine = {key: text for (owner, key), text in new.items() if owner == name}
        inputs = [key[6:] for key in mine if key.startswith("input ")]
        for key, text in mine.items():
            if not key.startswith("input "):
                print(f"{name}: {text}")
        if inputs:
            print(f"{name}: no description for: {', '.join(inputs[:8])}" + (f" and {len(inputs) - 8} more" if len(inputs) > 8 else ""))
    print(f"{len(listed['tools'])} tools, about {len(json.dumps(listed['tools'])) // 4} tokens of definitions, {len({n for n, _ in new})} with a defect" + (f" that the older list does not have, {len({n for n, _ in found} & {n for n, _ in known})} with a known one" if older else ""))
    kinds = collections.Counter(kind for _, kind in {(name, "bare input" if key.startswith("input ") else key) for name, key in new})
    print("tools per defect:", dict(kinds.most_common()) or "none")
    return 1 if new else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("list", "check", "call"))
    parser.add_argument("rest", nargs="*", help="check: the tools file. call: the tool name and its JSON arguments")
    parser.add_argument("--server", help="client config with one server")
    parser.add_argument("--world", help="folder with the seeded data; {world} becomes a copy of it")
    parser.add_argument("--out", help="list: where to write the tools file")
    parser.add_argument("--against", help="check: an older tools file; only defects that it does not have count")
    args = parser.parse_intermixed_args()
    if args.action == "check":
        sys.exit(report(json.load(open(args.rest[0])), json.load(open(args.against)) if args.against else None))
    if not args.server:
        parser.error("--server is needed")
    if args.world and not os.path.isdir(args.world):
        sys.exit(f"--world {args.world} does not exist: seed the data first. `list` often works without it")
    if args.world and "{world}" not in open(args.server).read():
        sys.exit("--world is given, but the server config never uses {world}: the call would work on the server's own data")
    with tempfile.TemporaryDirectory() as folder:
        if args.world:
            shutil.copytree(args.world, folder, dirs_exist_ok=True)
        use(args, folder)


def use(args, world):
    if args.action == "list":
        listed = read_list(args.server, world)
        text = json.dumps(listed, indent=1, ensure_ascii=False)
        open(args.out, "w").write(text) if args.out else print(text)
        print(f"{len(listed['tools'])} tools", file=sys.stderr)
        return
    client = connect(args.server, world)[1]
    result = client.request("tools/call", {"name": args.rest[0], "arguments": json.loads(args.rest[1]) if len(args.rest) > 1 else {}})
    text = "\n".join(c.get("text", f"[{c['type']}]") for c in result.get("content", []))
    print(f"{'ERROR' if result.get('isError') else 'ok'}, {len(text)} characters\n{text}")
    client.close()


if __name__ == "__main__":
    main()
