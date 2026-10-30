#!/usr/bin/env python3
"""Check skill routing: does each prompt in triggers.jsonl load the expected skill?

Run from a directory where the skills are installed for Claude Code (for example a scratch
project after `install.sh --link --agent claude`). Each prompt goes to `claude -p` in
stream-json mode; the Skill tool calls in the response are compared with `expect`.

    python3 evals/run_triggers.py [--limit N] [--skill NAME] [--model MODEL]
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent


def skills_loaded(prompt: str, model: str | None, timeout: int) -> list[str]:
    cmd = ["claude", "-p", prompt, "--output-format", "stream-json", "--verbose", "--max-turns", "2",
           "--allowedTools", "Skill"]
    if model:
        cmd += ["--model", model]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return ["<timeout>"]
    loaded: list[str] = []
    for line in proc.stdout.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event.get("type") != "assistant":
            continue
        for block in event.get("message", {}).get("content", []):
            if block.get("type") == "tool_use" and block.get("name") == "Skill":
                name = str(block.get("input", {}).get("skill", "")).split(":")[-1]
                loaded.append(name)
    return loaded


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--limit", type=int, default=0, help="only run the first N rows")
    parser.add_argument("--skill", help="only rows expecting this skill")
    parser.add_argument("--model", help="model to pass to claude")
    parser.add_argument("--timeout", type=int, default=180)
    args = parser.parse_args()

    rows = [json.loads(l) for l in (HERE / "triggers.jsonl").read_text().splitlines() if l.strip()]
    if args.skill:
        rows = [r for r in rows if r["expect"] == args.skill]
    if args.limit:
        rows = rows[: args.limit]

    hits: dict[str, list[bool]] = defaultdict(list)
    for row in rows:
        loaded = skills_loaded(row["prompt"], args.model, args.timeout)
        fi_loaded = [s for s in loaded if s == "futureagi" or "futureagi" in s]
        expect = row["expect"]
        ok = (not fi_loaded) if expect is None else (expect in loaded)
        hits[expect or "(none)"].append(ok)
        print(f"{'PASS' if ok else 'MISS'}  expect={expect!s:28} loaded={loaded}  {row['prompt'][:70]}")

    print()
    total = [ok for v in hits.values() for ok in v]
    for skill, results in sorted(hits.items()):
        print(f"{skill:30} {sum(results)}/{len(results)}")
    print(f"{'overall':30} {sum(total)}/{len(total)}")
    return 0 if all(total) else 1


if __name__ == "__main__":
    sys.exit(main())
