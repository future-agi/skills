#!/usr/bin/env python3
"""Copy shared content into every skill so each skill installs self-contained.

- shared/ground-rules.md replaces the block between the ground-rules markers in
  each skills/<name>/SKILL.md.
- shared/platform.md is copied to skills/<name>/references/platform.md.

Run after editing anything in shared/. `--check` exits non-zero instead of
writing when a skill is out of sync (used by CI and scripts/validate.py).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHARED = ROOT / "shared"
SKILLS = ROOT / "skills"
START = "<!-- BEGIN shared/ground-rules.md (edit there, then run scripts/sync_shared.py) -->"
END = "<!-- END shared/ground-rules.md -->"


def render_skill(text: str, rules: str) -> str:
    if START not in text or END not in text:
        raise ValueError("missing ground-rules markers")
    head, rest = text.split(START, 1)
    _, tail = rest.split(END, 1)
    return f"{head}{START}\n{rules.strip()}\n{END}{tail}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="report drift, don't write")
    args = parser.parse_args()

    rules = (SHARED / "ground-rules.md").read_text()
    platform = (SHARED / "platform.md").read_text()
    drift: list[str] = []

    for skill_md in sorted(SKILLS.glob("*/SKILL.md")):
        skill_dir = skill_md.parent
        try:
            wanted = render_skill(skill_md.read_text(), rules)
        except ValueError as exc:
            drift.append(f"{skill_md.relative_to(ROOT)}: {exc}")
            continue
        if wanted != skill_md.read_text():
            drift.append(f"{skill_md.relative_to(ROOT)}: ground rules out of sync")
            if not args.check:
                skill_md.write_text(wanted)

        target = skill_dir / "references" / "platform.md"
        if not target.exists() or target.read_text() != platform:
            drift.append(f"{target.relative_to(ROOT)}: platform reference out of sync")
            if not args.check:
                target.parent.mkdir(exist_ok=True)
                target.write_text(platform)

    if args.check and drift:
        print("\n".join(drift), file=sys.stderr)
        print("\nRun: python3 scripts/sync_shared.py", file=sys.stderr)
        return 1
    if not args.check:
        for line in drift:
            print(f"synced  {line.split(':')[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
