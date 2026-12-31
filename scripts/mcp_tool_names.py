#!/usr/bin/env python3
"""Check that every Future AGI MCP tool a skill names exists. Standard library only.

    mcp_tool_names.py                          problems in skills/, and the tools that only the new server has
    mcp_tool_names.py --refresh PLATFORM       rewrite mcp_tool_names.json from a checkout of future-agi/future-agi
        [--old LISTING.json]                   also replace the names of the old server (a saved tools/list answer)

mcp_tool_names.json holds names only: the tools of the new and of the old server, and the inputs that look like a tool
(`run_id`), so that these need no line in NOT_TOOLS.

A snake_case word counts as a tool name, and must be a known one, when it is
  1. in `backticks` as a whole or before arguments, and starts with a verb that tool names start with (`list_fired_alert`);
     `create_label()` with a parenthesis is code, so rule 1 skips it;
  2. in `backticks` right after "call", "calls" or "call the", whatever it starts with (call `mute_rule`);
  3. the value of a "tool" key in JSON;
  4. anywhere, code included, at most one or two letters away from a real tool (list_fired_alert).
Words that are none of ours go into NOT_TOOLS with the reason.
"""

from __future__ import annotations

import argparse
import difflib
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIST = Path(__file__).with_suffix(".json")
SEARCH = ("search_tools", "run_read_tool", "run_write_tool")  # mcp_server/surface.py; not in the catalog

WORD = r"[a-z][a-z0-9]*(?:_[a-z0-9]+)+"
QUOTED = re.compile(rf"`({WORD})(?=`|[ :=,]|\{{)")
CALLED = re.compile(rf"\b[Cc]all(?:s|ed|ing)?\s+(?:the\s+)?`({WORD})`")
TOOL_KEY = re.compile(rf'"tool":\s*"({WORD})"')
ANY = re.compile(rf"(?<![\w./$-])({WORD})(?![\w(])")

NOT_TOOLS = {word: why for why, words in {
    "Future AGI SDK method or argument": "add_label get_agreement get_pipeline_results remove_label run_test_name "
                                         "set_default_version set_global_tracer_provider set_input set_output",
    "field in an answer, or an error code": "check_failure draft_changed open_job_id preflight_status query_execution_available query_sampled query_status",
    "SQL column, or a number of session_audit.py": "start_context start_time",
    "option in the server's URL": "read_only",
    "metric of agent-learning-kit": "answer_relevancy",
    "optimizer result field": "stop_reason",
    "client option of the anthropic package": "open_telemetry",
    "tool of an example app": "create_refund get_data get_order list_orders read_ticket refund_order search_help_center search_knowledge_base send_email",
    "test case of an example": "answer_refusal",
    "retired tool, named in futureagi-investigate as one that is gone": "add_trace_tags get_span_tree submit_trace_scores",
}.items() for word in words.split()}


def load(path: Path = LIST) -> dict:
    return json.loads(path.read_text())


def problems(root: Path = ROOT, names: dict | None = None) -> list[str]:
    names = names or load()
    tools = set(names["new"]) | set(names["old"])
    fine = tools | set(names["inputs_like_tools"]) | set(NOT_TOOLS)
    verbs = {tool.split("_")[0] for tool in tools if "_" in tool}
    found = []
    for path in files(root):
        for number, line in enumerate(path.read_text().splitlines(), 1):
            suspects = {w for w in QUOTED.findall(line) if w.split("_")[0] in verbs}
            suspects |= {*CALLED.findall(line), *TOOL_KEY.findall(line)}
            near = {w: difflib.get_close_matches(w, tools, 1, 0.93) for w in {*ANY.findall(line)} | suspects if w not in fine}
            for word, like in sorted(near.items()):
                if like or word in suspects:
                    hint = f"; did you mean {like[0]}?" if like else ""
                    found.append(f"{path.relative_to(root)}:{number}: no MCP tool is called '{word}'{hint}")
    return found


def files(root: Path) -> list[Path]:
    return sorted(p for p in (root / "skills").rglob("*") if p.suffix in (".md", ".py", ".json", ".jsonl", ".sh"))


def new_only(root: Path = ROOT) -> dict[str, list[str]]:
    names, places = load(), {}
    for path in files(root):
        for word in set(ANY.findall(path.read_text())) & (set(names["new"]) - set(names["old"])):
            places.setdefault(word, []).append(str(path.relative_to(root / "skills")))
    return places


def input_names(schema) -> set[str]:
    if isinstance(schema, list):
        return set().union(*map(input_names, schema)) if schema else set()
    if not isinstance(schema, dict):
        return set()
    own = schema.get("properties")
    return (set(own) if isinstance(own, dict) else set()).union(*map(input_names, schema.values()))


def refresh(platform: Path, old: Path | None) -> None:
    catalog = platform / "futureagi/mcp_server/catalog"
    built = json.loads((catalog / "tools.generated.json").read_text())["tools"]
    declared = re.findall(r"^  - name: (\w+)", (catalog / "tools.yaml").read_text(), re.M)
    new = sorted({*declared, *(tool["name"] for tool in built), *SEARCH})
    verbs = {name.split("_")[0] for name in new if "_" in name}
    inputs = set().union(*(input_names(tool["inputSchema"]) for tool in built))
    commit = subprocess.run(["git", "-C", str(platform), "rev-parse", "--short=10", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    before = load() if LIST.exists() else {"old": [], "source": {}}
    LIST.write_text(json.dumps({
        "source": {
            "new": f"future-agi/future-agi at {commit}: tools.yaml and tools.generated.json in futureagi/mcp_server/catalog, plus the three search tools",
            "old": f"tools/list answer in {old.name}, read before the search tools existed" if old else before["source"].get("old", ""),
        },
        "new": new,
        "old": sorted(tool["name"] for tool in json.loads(old.read_text())["tools"]) if old else before["old"],
        "inputs_like_tools": sorted(name for name in inputs if "_" in name and name.split("_")[0] in verbs and name not in new),
    }, indent=1) + "\n")
    print(f"{LIST.name}: {len(new)} new, {len(load()['old'])} old")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--refresh", type=Path, metavar="PLATFORM")
    parser.add_argument("--old", type=Path, metavar="LISTING")
    args = parser.parse_args()
    if args.refresh:
        refresh(args.refresh, args.old)
        return 0
    for name, places in sorted(new_only().items()):
        print(f"only on the new server: {name} ({', '.join(places)})")
    found = problems()
    print("\n".join(f"FAIL {p}" for p in found) or "OK  every MCP tool named in skills/ exists")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
