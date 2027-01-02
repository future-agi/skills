#!/usr/bin/env python3
"""Generate CAPABILITIES.md from capabilities.json and check skill coverage.

Coverage rules (`--check`, also run by scripts/validate.py):
  - every skill has a capability, and every capability's files exist;
  - every reference file (except the shared platform.md) is in a capability;
  - every skill has a positive routing prompt in evals/triggers.jsonl, no prompt
    expects an unknown skill, and at least one prompt expects none;
  - the hub skill's routing table has a row for every other skill;
  - CAPABILITIES.md matches capabilities.json.

Without `--check`, CAPABILITIES.md is rewritten.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HUB = "futureagi"
DEPTHS = {"workflow": "Workflow", "pointer": "Pointer only"}


def render(data: dict) -> str:
    out = [
        "# Capability index",
        "",
        "<!-- Generated from capabilities.json by scripts/capabilities.py. Do not edit. -->",
        "",
        "What the skills in this repo cover, by stage of the agent lifecycle. **Workflow** means a skill carries",
        "guidance for the task. **Pointer only** means it is mentioned, with no procedure of its own. The skills",
        "are specific to Future AGI; general coding tasks are out of scope.",
    ]
    for area in data["areas"]:
        out += ["", f"## {area['area']}", "", "| Capability | Skill | Depth | Where |", "| --- | --- | --- | --- |"]
        for cap in area["capabilities"]:
            skill = cap["skill"]
            where = ", ".join(f"[{Path(d).name}](skills/{skill}/{d})" for d in cap["docs"])
            out.append(f"| {cap['name']} | `{skill}` | {DEPTHS[cap['depth']]} | {where} |")
    return "\n".join(out) + "\n"


def check(root: Path = ROOT) -> list[str]:
    try:
        data = json.loads((root / "capabilities.json").read_text())
        caps = [cap for area in data["areas"] for cap in area["capabilities"]]
        triggers = [json.loads(l) for l in (root / "evals/triggers.jsonl").read_text().splitlines() if l.strip()]
        expected = [row["expect"] for row in triggers]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return [f"capabilities.json or evals/triggers.jsonl unreadable: {exc!r}"]

    skills = {p.name for p in (root / "skills").iterdir() if p.is_dir()}
    problems: list[str] = []
    indexed: set[str] = set()
    for cap in caps:
        name, skill, docs = cap.get("name"), cap.get("skill"), cap.get("docs")
        if not name or not docs or cap.get("depth") not in DEPTHS:
            problems.append(f"capabilities.json: '{name}' needs a name, docs and a depth of {'/'.join(DEPTHS)}")
            continue
        if skill not in skills:
            problems.append(f"capabilities.json: '{name}' names unknown skill '{skill}'")
            continue
        for doc in docs:
            if not (root / "skills" / skill / doc).is_file():
                problems.append(f"capabilities.json: '{name}' points at missing file skills/{skill}/{doc}")
            indexed.add(f"{skill}/{doc}")

    hub = root / "skills" / HUB / "SKILL.md"
    rows = [l for l in hub.read_text().splitlines() if l.startswith("|")] if hub.is_file() else []
    for skill in sorted(skills):
        if not any(cap.get("skill") == skill for cap in caps):
            problems.append(f"capabilities.json: no capability for skill '{skill}'")
        for ref in sorted((root / "skills" / skill / "references").glob("*.md")):
            key = f"{skill}/references/{ref.name}"
            if ref.name != "platform.md" and key not in indexed:
                problems.append(f"capabilities.json: skills/{key} is not in any capability")
        if skill not in expected:
            problems.append(f"evals/triggers.jsonl: no prompt expects skill '{skill}'")
        if skill != HUB and not any(f"| `{skill}` |" in row for row in rows):
            problems.append(f"skills/{HUB}/SKILL.md: routing table has no row for '{skill}'")
    for skill in sorted({e for e in expected if e is not None} - skills):
        problems.append(f"evals/triggers.jsonl: expects unknown skill '{skill}'")
    if None not in expected:
        problems.append("evals/triggers.jsonl: needs a prompt that expects no skill")

    if not problems:
        index = root / "CAPABILITIES.md"
        if not index.is_file() or index.read_text() != render(data):
            problems.append("CAPABILITIES.md is stale; run: python3 scripts/capabilities.py")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="report coverage gaps and drift, don't write")
    args = parser.parse_args()
    if not args.check:
        (ROOT / "CAPABILITIES.md").write_text(render(json.loads((ROOT / "capabilities.json").read_text())))
    problems = check()
    if problems:
        print("\n".join(problems), file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
