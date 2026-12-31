#!/usr/bin/env python3
"""Publish skill folders from a git repository to the Future AGI skills library.

    skills_repo.py diff skills/refund-policy --label production
    skills_repo.py push skills/* --dry-run
    skills_repo.py push skills/* --label review

Only committed, tracked text files are sent, byte for byte. Each version note
ends with [git <commit>], so a version leads back to its commit, and a push
stops when the newest version was not published from this branch's history.
It never moves a protected label and never publishes a suspected secret.
Python 3.9+, no packages.

Needs FI_API_KEY and FI_SECRET_KEY; FI_BASE_URL and FI_WORKSPACE_ID are optional.
Exit codes: 0 done or no difference, 1 difference found by diff, 2 stopped.
"""

from __future__ import annotations

import argparse
import difflib
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

MARK = re.compile(r"\[git ([0-9a-f]{7,40})\]")


class Stop(Exception):
    pass


def api(method: str, path: str, body: dict | None = None, **query) -> dict:
    keys = {name: os.environ.get(name) for name in ("FI_API_KEY", "FI_SECRET_KEY")}
    if missing := [name for name, value in keys.items() if not value]:
        raise Stop(f"set {' and '.join(missing)}")
    headers = {"X-Api-Key": keys["FI_API_KEY"], "X-Secret-Key": keys["FI_SECRET_KEY"], "Content-Type": "application/json"}
    if os.environ.get("FI_WORKSPACE_ID"):
        headers["X-Workspace-Id"] = os.environ["FI_WORKSPACE_ID"]
    url = (os.environ.get("FI_BASE_URL") or "https://api.futureagi.com").rstrip("/") + "/model-hub/skills/" + path
    if query:
        url += "?" + urllib.parse.urlencode(query)
    data = None if body is None else json.dumps(body).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data, headers, method=method), timeout=60) as reply:
            return json.load(reply)["result"]
    except urllib.error.HTTPError as error:
        try:
            answer = json.load(error)
        except ValueError:
            answer = {}
        detail = answer.get("detail")
        lines = [f"{error.code} {answer.get('code', '')}: {answer.get('message', error.reason)}"]
        lines += findings(detail.get("items", [])) if isinstance(detail, dict) else []
        raise Stop("\n".join(lines)) from None
    except urllib.error.URLError as error:
        raise Stop(f"cannot reach {url.split('?')[0]}: {error.reason}") from None


def findings(items: list[dict]) -> list[str]:
    return [f"  {item['severity']} {item['code']} {item.get('path', '')}:{item.get('line', '')} {item['message']}" for item in items if item["severity"] != "info"]


def git(folder: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(folder), *args], capture_output=True, text=True)
    if done.returncode:
        raise Stop(f"git {args[0]}: {done.stderr.strip()}")
    return done.stdout


def read_folder(folder: Path, exclude: list[str]) -> list[dict]:
    if not (folder / "SKILL.md").is_file():
        raise Stop("no SKILL.md in this folder")
    files, refused = [], []
    for path in filter(None, git(folder, "ls-files", "-z", "--", ".").split("\0")):
        if any(fnmatch.fnmatch(path, pattern) for pattern in exclude):
            continue
        if (folder / path).is_symlink() or not (folder / path).is_file():
            refused.append(path)
            continue
        try:
            files.append({"path": path, "content": (folder / path).read_bytes().decode("utf-8")})
        except UnicodeDecodeError:
            refused.append(path)
    if refused:
        raise Stop(f"not plain text files, so the library cannot store them: {', '.join(refused)}. Remove them or pass --exclude")
    if not any(file["path"] == "SKILL.md" for file in files):
        raise Stop("SKILL.md is not tracked by git")
    return files


def skill_name(files: list[dict]) -> str:
    root = next(file["content"] for file in files if file["path"] == "SKILL.md")
    found = re.search(r"^name:\s*[\"']?([a-z0-9-]+)", root.split("\n---", 1)[0], re.M)
    if not found:
        raise Stop("SKILL.md has no name between its --- lines")
    return found[1]


def diff(folder: Path, args: argparse.Namespace) -> int:
    local = {file["path"]: file["content"] for file in read_folder(folder, args.exclude)}
    name = skill_name([{"path": "SKILL.md", "content": local["SKILL.md"]}])
    skill = next((row for row in api("GET", "", search=name, page_size=100)["results"] if row["name"] == name), None)
    if not skill:
        raise Stop(f"the library has no skill named {name}")
    labels = {label["name"]: label["version"] for label in skill["labels"]}
    wanted = args.label or "production"
    number = args.version or (skill["latest_version"] if wanted == "latest" else labels.get(wanted))
    if not number:
        raise Stop(f"{name} has no label {wanted}, only {labels or 'versions without a label'}")
    # Hashes first: reading the texts counts as a fetch and would make an unused skill look used.
    hashes = {file["path"]: file["sha256"] for file in api("GET", f"{skill['id']}/versions/{number}/")["files"]}
    mine = {path: hashlib.sha256(content.encode()).hexdigest() for path, content in local.items()}
    where = f"library v{number}"
    changed = [path for path in sorted(mine.keys() | hashes.keys()) if mine.get(path) != hashes.get(path)]
    theirs = {}
    if changed:
        theirs = {file["path"]: file["content"] for file in api("GET", "resolve/", name=name, version=number, include_content="true")["files"]}
    for path in changed:
        lines = difflib.unified_diff(theirs.get(path, "").splitlines(), local.get(path, "").splitlines(), f"{where}/{path}", f"local/{path}", lineterm="")
        print("\n".join(lines) or f"{path}: only line endings differ")
    print(f"{folder}: {len(changed)} file(s) differ from {where}" if changed else f"{folder}: same as {where}")
    return 1 if changed else 0


def push(folder: Path, args: argparse.Namespace) -> int:
    files = read_folder(folder, args.exclude)
    if git(folder, "status", "--porcelain", "--", ".").strip():
        if not args.dry_run:
            raise Stop("uncommitted or untracked files here: commit them first, so that the version matches a commit")
        print(f"{folder}: has uncommitted or untracked files; a real push stops until they are committed")
    body = {"files": files, "labels": args.label and [args.label] or [], "acknowledge_warnings": args.accept_warnings}
    plan = api("POST", "publish/", {**body, "dry_run": True})
    warnings = findings(plan["checks"]["items"])
    if any(item["code"] == "secret_suspected" for item in plan["checks"]["items"]):
        raise Stop("\n".join(["a file seems to hold a password or key, and a published version cannot be edited. Take it out:", *warnings]))
    if warnings:
        print("\n".join([f"{plan['name']}: accepted warnings", *warnings]))
    head, commit = plan["head_version"], git(folder, "rev-parse", "HEAD").strip()
    if plan["action"] == "publish" and head:
        base = api("GET", f"{plan['skill_id']}/versions/{head}/")
        lost = sorted({file["path"] for file in base["files"]} - {file["path"] for file in files})
        print(f"{plan['name']}: v{head} -> v{plan['next_version']} {plan['changes']}" + (f" removes {', '.join(lost)}" if lost else ""))
        mark = MARK.search(base["note"] or "")
        if not args.replace_newer:
            hint = f"Compare with: skills_repo.py diff {folder} --version {head}. Bring its changes into git, then push with --replace-newer"
            if not mark:
                raise Stop(f"v{head} was not published from git, so this push would undo that edit. {hint}")
            if subprocess.run(["git", "-C", str(folder), "merge-base", "--is-ancestor", mark[1], commit], capture_output=True).returncode:
                raise Stop(f"v{head} comes from commit {mark[1][:12]}, which is not in this branch (in CI, check out with fetch-depth: 0). {hint}")
    else:
        print(f"{plan['name']}: " + (f"same as v{head}" if plan["action"] == "unchanged" else f"new skill, {plan['file_count']} file(s)"))
    if args.dry_run or (plan["action"] == "unchanged" and not args.label):
        return 0
    subject = args.note or git(folder, "log", "-1", "--format=%s", "--", ".").strip()
    done = api("POST", "publish/", {
        **body,
        "note": f"{subject[:1900]} [git {commit}]",
        "expected_digest": plan["candidate_digest"],
        "expected_head_version": head,
        "expected_head_digest": plan["head_digest"],
    })
    version, labels = done["version"], {label["name"]: label["version"] for label in done["skill"]["labels"]}
    print(f"{plan['name']}: v{version['number']} {version['digest']} labels {labels or 'none'}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["diff", "push"])
    parser.add_argument("folders", nargs="+", type=Path)
    parser.add_argument("--label", help="diff: compare with this label (default production); push: also move this unprotected label")
    parser.add_argument("--version", type=int, help="diff: compare with this version")
    parser.add_argument("--note", help="push: version note (default: subject of the last commit of the folder)")
    parser.add_argument("--exclude", action="append", default=[], metavar="GLOB", help="leave files out, for example 'evals/*'")
    parser.add_argument("--dry-run", action="store_true", help="push: run the server checks and write nothing")
    parser.add_argument("--accept-warnings", action="store_true", help="push: publish with warnings that a person has read (never a suspected secret)")
    parser.add_argument("--replace-newer", action="store_true", help="push: replace a version that is not in this branch's history")
    args = parser.parse_args()
    worst = 0
    for folder in args.folders:
        if folder.is_file():  # skills/* also matches a README
            continue
        try:
            worst = max(worst, {"diff": diff, "push": push}[args.command](folder, args))
        except Stop as stop:
            print(f"{folder}: {stop}", file=sys.stderr)
            worst = 2
    return worst


if __name__ == "__main__":
    sys.exit(main())
