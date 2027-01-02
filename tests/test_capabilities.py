"""The coverage check passes on this repo and catches each kind of gap. Standard library only."""

import json
import shutil
import sys
import tempfile
from pathlib import Path

from _check import check, done

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import capabilities  # noqa: E402

check("repo has no coverage gaps", not capabilities.check(), capabilities.check())


def expect_problem(label: str, needle: str, mutate) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "repo"
        for name in ("skills", "evals"):
            shutil.copytree(ROOT / name, root / name)
        for name in ("capabilities.json", "CAPABILITIES.md"):
            shutil.copy(ROOT / name, root / name)
        mutate(root)
        problems = capabilities.check(root)
        check(label, any(needle in p for p in problems), problems)


def edit(path: str, old: str, new: str):
    def mutate(root: Path) -> None:
        target = root / path
        text = target.read_text()
        assert old in text, f"{path}: '{old}' not found"
        target.write_text(text.replace(old, new))

    return mutate


def add_skill(root: Path) -> None:
    (root / "skills/new-skill").mkdir()


def drop_negatives(root: Path) -> None:
    path = root / "evals/triggers.jsonl"
    rows = [l for l in path.read_text().splitlines() if l.strip() and json.loads(l)["expect"] is not None]
    path.write_text("\n".join(rows) + "\n")


expect_problem("new skill without a capability", "no capability for skill 'new-skill'", add_skill)
expect_problem("new skill without a routing prompt", "no prompt expects skill 'new-skill'", add_skill)
expect_problem("new skill without a hub row", "no row for 'new-skill'", add_skill)
expect_problem("unindexed reference", "is not in any capability",
               lambda root: (root / "skills/futureagi/references/extra.md").write_text("x\n"))
expect_problem("missing reference", "points at missing file",
               lambda root: (root / "skills/futureagi-tracing/references/typescript.md").unlink())
expect_problem("unknown skill in a prompt", "expects unknown skill 'futureagi-nope'",
               edit("evals/triggers.jsonl", '"futureagi-gateway"', '"futureagi-nope"'))
expect_problem("no negative prompt", "expects no skill", drop_negatives)
expect_problem("stale index", "CAPABILITIES.md is stale",
               edit("CAPABILITIES.md", "Runtime guardrails", "Guardrails"))

done()
