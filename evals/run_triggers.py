#!/usr/bin/env python3
"""Check skill routing: does each prompt in triggers.jsonl load the expected skill?

Run from a directory where the skills are installed for Claude Code (for example a scratch
project after `install.sh --link --agent claude`). Each prompt goes to `claude -p`; the run is
stopped at the first Future AGI skill that Claude loads, or after two turns without one.

    python3 evals/run_triggers.py [--model MODEL] [--workers 8] [--out results.jsonl]
                                  [--limit N] [--sample N] [--skill NAME] [--misses results.jsonl]
                                  [--rows rows.jsonl] [--follow TURNS]
                                  [--claude-arg=ARG ...]

A row passes when the expected skill is among the skills of that first choice, or, for
`"expect": null`, when no Future AGI skill loads. A run that ends without a usable answer
(timeout, API error) counts as an error, not as a pass. A row may carry `"also_ok"`, a second
skill that would do; it is counted apart. `--follow` lets the run go on for that many turns and
looks at the last skill loaded: does a wrong first choice hand over to the right skill? Use a clean CLAUDE_CONFIG_DIR, so that
your own skills, plugins and memory don't take part.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import subprocess
import sys
import threading
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOLS = "Bash,Read,Edit,Write,Skill"


def is_ours(skill: str) -> bool:
    return "futureagi" in skill


def run_row(prompt: str, model: str | None, timeout: int, extra: list[str], follow: int = 0) -> dict:
    """Return the skills Claude loads, the models that answered, tokens used and an error, if any."""
    cmd = ["claude", "-p", prompt, "--output-format", "stream-json", "--verbose", "--max-turns", str(follow or 2),
           "--tools", TOOLS, "--allowedTools", "Skill", "--strict-mcp-config", "--no-session-persistence", *extra]
    if model:
        cmd += ["--model", model]
    env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE" and not k.startswith(("CLAUDE_CODE_", "CLAUDE_EFFORT", "CLAUDE_PID"))}
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, text=True, env=env)
    timed_out = threading.Event()
    timer = threading.Timer(timeout, lambda: (timed_out.set(), proc.kill()))
    timer.start()
    loaded: list[str] = []
    models: set[str] = set()
    usage: dict[str, dict] = {}
    error = None
    answered = False
    try:
        for line in proc.stdout:
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            kind = event.get("type")
            if kind == "assistant":
                message = event.get("message", {})
                if event.get("error") or message.get("model") == "<synthetic>":
                    error = str(event.get("error") or "synthetic message")
                    continue
                answered = True
                models.add(str(message.get("model")))
                usage[message.get("id", "")] = message.get("usage", {})
                for block in message.get("content", []):
                    if block.get("type") == "tool_use" and block.get("name") == "Skill":
                        loaded.append(str(block.get("input", {}).get("skill", "")).split(":")[-1])
            elif kind == "user" and not follow and any(map(is_ours, loaded)):
                break  # the first choice is made
            elif kind == "result" and event.get("subtype") not in ("success", "error_max_turns"):
                error = str(event.get("subtype"))
            elif kind == "result" and event.get("is_error") and event.get("subtype") == "success":
                error = "api error"
    finally:
        timer.cancel()
        proc.kill()
        proc.wait()
    if timed_out.is_set():
        error = "timeout"
    elif not answered:
        error = error or "no answer"
    keys = ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")
    tokens = {k: sum(u.get(k) or 0 for u in usage.values()) for k in keys}
    return {"loaded": loaded, "models": sorted(models), "tokens": tokens, "error": error}


def passed(expect: str | None, loaded: list[str]) -> bool:
    return not any(map(is_ours, loaded)) if expect is None else expect in loaded


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--limit", type=int, default=0, help="only run the first N rows")
    parser.add_argument("--sample", type=int, default=0, help="run N rows, spread over the skills (fixed seed)")
    parser.add_argument("--skill", help="only rows expecting this skill")
    parser.add_argument("--misses", help="only rows that failed in this earlier --out file")
    parser.add_argument("--rows", type=Path, default=HERE / "triggers.jsonl", help="file with the rows")
    parser.add_argument("--follow", type=int, default=0, help="run up to N turns and judge the last skill loaded")
    parser.add_argument("--model", help="model to pass to claude")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--out", help="write one JSON line per row")
    parser.add_argument("--claude-arg", action="append", default=[], help="extra argument for claude; repeatable")
    args = parser.parse_args()

    rows = [json.loads(l) for l in args.rows.read_text().splitlines() if l.strip()]
    if args.skill:
        rows = [r for r in rows if r["expect"] == args.skill]
    if args.misses:
        failed = {r["prompt"] for r in map(json.loads, Path(args.misses).read_text().splitlines()) if not r["ok"]}
        rows = [r for r in rows if r["prompt"] in failed]
    if args.sample:
        groups: dict[str, list[dict]] = defaultdict(list)
        rng = random.Random(7)
        for row in rng.sample(rows, len(rows)):
            groups[str(row["expect"])].append(row)
        spread = [row for rank in range(len(rows)) for g in sorted(groups) for row in groups[g][rank:rank + 1]]
        rows = spread[: args.sample]
    if args.limit:
        rows = rows[: args.limit]

    def work(row: dict) -> dict:
        got = run_row(row["prompt"], args.model, args.timeout, args.claude_arg, args.follow)
        choice = [s for s in got["loaded"] if is_ours(s)][-1:] if args.follow else got["loaded"]
        ok = got["error"] is None and passed(row["expect"], choice)
        got["ok_or_second"] = ok or (got["error"] is None and row.get("also_ok") in choice)
        mark = "PASS" if ok else "ERR " if got["error"] else "MISS"
        print(f"{mark}  expect={row['expect']!s:28} loaded={got['loaded']} {got['error'] or ''} {row['prompt'][:70]}", flush=True)
        return {**row, "ok": ok, **got}

    with ThreadPoolExecutor(max(1, args.workers)) as pool:
        results = list(pool.map(work, rows))
    if args.out:
        Path(args.out).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in results))

    hits: dict[str, list[bool]] = defaultdict(list)
    for r in results:
        hits[r["expect"] or "(none)"].append(r["ok"])
    print()
    for skill, oks in sorted(hits.items()):
        print(f"{skill:30} {sum(oks)}/{len(oks)}")
    print(f"{'overall':30} {sum(r['ok'] for r in results)}/{len(results)}, {sum(bool(r['error']) for r in results)} errors")
    if any(r.get("also_ok") for r in results):
        print(f"{'overall, second skill counted':30} {sum(r['ok_or_second'] for r in results)}/{len(results)}")
    print("models:", sorted({m for r in results for m in r["models"]}))
    print("tokens:", {k: sum(r["tokens"][k] for r in results) for k in (results[0]["tokens"] if results else {})})
    return 0 if results and all(r["ok"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
