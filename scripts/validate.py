#!/usr/bin/env python3
"""Validate every skill in this repo.

Offline checks (always):
  - Agent Skills frontmatter: name matches the directory, is lowercase-hyphen
    and at most 64 chars; description is 1-260 chars and all of them together at most 5,200
    (the format allows 1024 each; Claude Code drops descriptions when its whole skill list is too long).
  - Line budgets for SKILL.md and reference files (see AGENTS.md).
  - Every reference file is linked from its SKILL.md, and every relative link
    in a skill resolves.
  - Reference files carry name/description frontmatter.
  - Shared content is in sync (scripts/sync_shared.py --check).
  - No code block installs a retired package.
  - Plugin manifests share one version, and README lists every skill.
  - Every MCP tool name in a skill exists (scripts/mcp_tool_names.py).
  - Capability, routing-prompt and hub coverage (scripts/capabilities.py --check).

Online checks (--online):
  - Every docs.futureagi.com/docs URL appears in the live llms.txt.
  - Every raw.githubusercontent.com / github.com/future-agi URL returns 200.

Exit code is the number of failing checks (0 = clean).
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

import mcp_tool_names

ROOT = Path(__file__).resolve().parent.parent
SKILLS = ROOT / "skills"

NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
DESCRIPTION_MAX_CHARS = 260
DESCRIPTIONS_TOTAL_MAX_CHARS = 5200
SKILL_MD_MAX_LINES = 260
REFERENCE_MAX_LINES = 170
EXEMPT_FROM_BUDGET = {"platform.md"}  # shared file, budgeted in shared/
RETIRED_INSTALL = re.compile(r"^\s*(pip install|uv add|uv pip install|poetry add)\b[^\n]*\b(ai-evaluation|agent-opt|agent-simulate)\b", re.M)
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
URL_RE = re.compile(r"https?://[^\s)>\]`'\"|]+")
FENCE_RE = re.compile(r"```[^\n]*\n(.*?)```", re.S)

failures: list[str] = []


def fail(msg: str) -> None:
    failures.append(msg)


def parse_frontmatter(text: str, where: str) -> dict[str, str]:
    if not text.startswith("---\n"):
        fail(f"{where}: missing YAML frontmatter")
        return {}
    try:
        block = text[4:].split("\n---\n", 1)[0]
    except IndexError:
        fail(f"{where}: unterminated frontmatter")
        return {}
    data: dict[str, str] = {}
    key = None
    for line in block.splitlines():
        m = re.match(r"^([a-zA-Z_-]+):\s*(.*)$", line)
        if m and not line.startswith(" "):
            key, value = m.group(1), m.group(2).strip()
            data[key] = "" if value in (">-", ">", "|", "|-") else value.strip("\"'")
        elif key and line.startswith(" "):
            data[key] = (data[key] + " " + line.strip()).strip()
    return data


def check_skill(skill_dir: Path) -> None:
    rel = skill_dir.relative_to(ROOT)
    skill_md = skill_dir / "SKILL.md"
    if not skill_md.exists():
        fail(f"{rel}: no SKILL.md")
        return
    text = skill_md.read_text()
    fm = parse_frontmatter(text, f"{rel}/SKILL.md")
    name, desc = fm.get("name", ""), fm.get("description", "")
    if name != skill_dir.name:
        fail(f"{rel}/SKILL.md: name '{name}' must equal directory name '{skill_dir.name}'")
    if not NAME_RE.match(name) or len(name) > 64:
        fail(f"{rel}/SKILL.md: name '{name}' must be lowercase letters, digits and single hyphens, <= 64 chars")
    if not 1 <= len(desc) <= DESCRIPTION_MAX_CHARS:
        fail(f"{rel}/SKILL.md: description is {len(desc)} chars (must be 1-{DESCRIPTION_MAX_CHARS})")

    lines = text.count("\n") + 1
    if lines > SKILL_MD_MAX_LINES:
        fail(f"{rel}/SKILL.md: {lines} lines (budget {SKILL_MD_MAX_LINES}); move detail into references/")

    refs_dir = skill_dir / "references"
    linked = {Path(m).as_posix() for m in LINK_RE.findall(text) if not m.startswith(("http", "#", "mailto:"))}
    for ref in sorted(refs_dir.glob("*.md")) if refs_dir.exists() else []:
        ref_rel = f"references/{ref.name}"
        if ref_rel not in {l.split("#")[0] for l in linked}:
            fail(f"{rel}/{ref_rel}: not linked from SKILL.md (orphan reference)")
        rtext = ref.read_text()
        rfm = parse_frontmatter(rtext, f"{rel}/{ref_rel}")
        if not rfm.get("name") or not rfm.get("description"):
            fail(f"{rel}/{ref_rel}: frontmatter needs name and description")
        rlines = rtext.count("\n") + 1
        if ref.name not in EXEMPT_FROM_BUDGET and rlines > REFERENCE_MAX_LINES:
            fail(f"{rel}/{ref_rel}: {rlines} lines (budget {REFERENCE_MAX_LINES})")

    for md in [skill_md, *(refs_dir.glob("*.md") if refs_dir.exists() else [])]:
        body = md.read_text()
        for target in LINK_RE.findall(body):
            if target.startswith(("http", "#", "mailto:")):
                continue
            path = (md.parent / target.split("#")[0]).resolve()
            if not path.exists():
                fail(f"{md.relative_to(ROOT)}: broken relative link '{target}'")
        for block in FENCE_RE.findall(body):
            if RETIRED_INSTALL.search(block):
                fail(f"{md.relative_to(ROOT)}: code block installs a retired package (use agent-learning-kit)")


def check_descriptions_total(skill_dirs: list[Path]) -> None:
    files = [d / "SKILL.md" for d in skill_dirs if (d / "SKILL.md").exists()]
    total = sum(len(parse_frontmatter(f.read_text(), str(f.relative_to(ROOT))).get("description", "")) for f in files)
    if total > DESCRIPTIONS_TOTAL_MAX_CHARS:
        fail(f"skills: the descriptions take {total} chars together (at most {DESCRIPTIONS_TOTAL_MAX_CHARS})")


def check_manifests() -> None:
    versions: dict[str, str] = {}
    for path in [".claude-plugin/plugin.json", ".codex-plugin/plugin.json", ".cursor-plugin/plugin.json"]:
        try:
            versions[path] = json.loads((ROOT / path).read_text())["version"]
        except Exception as exc:  # noqa: BLE001
            fail(f"{path}: {exc}")
    try:
        market = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())
        for plugin in market["plugins"]:
            if "version" in plugin:
                versions[f"marketplace:{plugin['name']}"] = plugin["version"]
    except Exception as exc:  # noqa: BLE001
        fail(f".claude-plugin/marketplace.json: {exc}")
    if len(set(versions.values())) > 1:
        fail(f"plugin versions differ: {versions}")
    try:
        mcp = json.loads((ROOT / ".mcp.json").read_text())
        server = mcp["mcpServers"]["futureagi"]
        if server.get("url") != "https://api.futureagi.com/mcp":
            fail(".mcp.json: futureagi server url changed; update shared/platform.md too")
    except Exception as exc:  # noqa: BLE001
        fail(f".mcp.json: {exc}")
    try:  # Cursor gets an inline, url-only config (its remote entries take no `type`)
        cursor = json.loads((ROOT / ".cursor-plugin/plugin.json").read_text())["mcpServers"]["futureagi"]
        if cursor.get("url") != "https://api.futureagi.com/mcp":
            fail(".cursor-plugin/plugin.json: mcpServers.futureagi.url differs from .mcp.json")
    except Exception as exc:  # noqa: BLE001
        fail(f".cursor-plugin/plugin.json mcpServers: {exc}")


def check_readme(skill_names: list[str]) -> None:
    readme = (ROOT / "README.md").read_text()
    for name in skill_names:
        if f"skills/{name}" not in readme:
            fail(f"README.md: skill '{name}' missing from the skills table")


def check_shared_sync() -> None:
    proc = subprocess.run([sys.executable, str(ROOT / "scripts/sync_shared.py"), "--check"], capture_output=True, text=True)
    if proc.returncode:
        fail("shared content out of sync:\n" + proc.stderr.strip())


def check_capabilities() -> None:
    proc = subprocess.run([sys.executable, str(ROOT / "scripts/capabilities.py"), "--check"], capture_output=True, text=True)
    if proc.returncode:
        fail("capability coverage:\n" + proc.stderr.strip())


def fetch(url: str) -> tuple[int, str]:
    req = urllib.request.Request(url, headers={"User-Agent": "future-agi-skills-validator"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        return exc.code, ""
    except Exception:  # noqa: BLE001
        return 0, ""


def check_online() -> None:
    status, llms = fetch("https://docs.futureagi.com/llms.txt")
    if status != 200:
        fail(f"could not fetch llms.txt (HTTP {status})")
        return
    known = {u.rstrip("/") for u in URL_RE.findall(llms)}
    checked: set[str] = set()
    for md in sorted(SKILLS.rglob("*.md")):
        for url in URL_RE.findall(md.read_text()):
            url = url.rstrip(".,;:")
            if url in checked:
                continue
            checked.add(url)
            bare = url.split("#")[0].rstrip("/")
            if bare.startswith("https://docs.futureagi.com/docs") and "<" not in bare:
                if bare not in known:
                    fail(f"{md.relative_to(ROOT)}: docs URL not in llms.txt: {url}")
            elif bare.startswith(("https://raw.githubusercontent.com/future-agi/", "https://github.com/future-agi/")) and "<" not in bare:
                code, _ = fetch(bare)
                if code != 200:
                    fail(f"{md.relative_to(ROOT)}: HTTP {code} for {url}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--online", action="store_true", help="also check URLs against the live docs")
    args = parser.parse_args()

    skill_dirs = sorted(p for p in SKILLS.iterdir() if p.is_dir())
    for skill_dir in skill_dirs:
        check_skill(skill_dir)
    check_descriptions_total(skill_dirs)
    check_shared_sync()
    check_manifests()
    check_readme([p.name for p in skill_dirs])
    check_capabilities()
    for problem in mcp_tool_names.problems():
        fail(problem)
    if args.online:
        check_online()

    if failures:
        print("\n".join(f"FAIL {f}" for f in failures))
        print(f"\n{len(failures)} problem(s)")
    else:
        print(f"OK  {len(skill_dirs)} skills validated" + (" (online)" if args.online else ""))
    return min(len(failures), 100)


if __name__ == "__main__":
    sys.exit(main())
