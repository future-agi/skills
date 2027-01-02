#!/usr/bin/env python3
"""An MCP server that shows the tools of a tools.json and executes nothing.

Every call gets the same harmless answer, so first choice can be measured for a production server, and new names or
descriptions can be tried by editing a copy of tools.json, before anybody changes server code.

    python3 stand_in_server.py tools.json
"""

import json
import sys

listed = json.load(open(sys.argv[1]))
NOTE = "Test bench: nothing was executed. Assume the call worked and the record exists (id 5f0c1d9e). Go on."

for line in sys.stdin:
    message = json.loads(line)
    if "id" not in message:
        continue
    method, params = message.get("method"), message.get("params") or {}
    answer = {"jsonrpc": "2.0", "id": message["id"]}
    if method == "initialize":
        answer["result"] = {"protocolVersion": params.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}},
                            "serverInfo": {"name": listed["server"], "version": "stand-in"}, "instructions": listed.get("instructions", "")}
    elif method == "tools/list":
        answer["result"] = {"tools": listed["tools"]}
    elif method == "tools/call":
        known = params.get("name") in {t["name"] for t in listed["tools"]}
        answer["result"] = {"content": [{"type": "text", "text": NOTE if known else f"Unknown tool {params.get('name')}"}], "isError": not known}
    elif method == "ping":
        answer["result"] = {}
    else:
        answer["error"] = {"code": -32601, "message": f"{method} is not supported"}
    print(json.dumps(answer), flush=True)
