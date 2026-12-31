#!/usr/bin/env python3
"""Write labelled first-choice requests with Claude Code. One session writes them without seeing your tools, another labels them.

    python3 write_requests.py --about about.md --jobs jobs.txt --tools tools.json --count 120 --out choice.jsonl

about.md: what the product is and who uses it, in their words, and after a line "## Tools" what each tool really does.
          Only the labelling session sees that part.
jobs.txt: one job per line that people come with ("find out why an order is late"), not one line per tool.

About 15% of the requests need no tool and 10% ask for something next to what the product can do. The rest is spread evenly
over the jobs. It spends model credits and prints how much.
"""

import argparse
import collections
import concurrent.futures as cf
import hashlib
import itertools
import json
import math
import random
import re
import subprocess
import tempfile
from pathlib import Path

PEOPLE = [
    "somebody in the first hour with the product, unsure of its vocabulary", "an expert who types as little as possible",
    "a manager who avoids technical words", "somebody whose first language is not English, with short, imperfect sentences",
    "an engineer on call at night who wants the cause now", "an analyst who asks for exact numbers and periods",
    "somebody who pastes an ID, a name or an error text", "somebody who continues an earlier talk and repeats only half of it",
]
STYLES = ["five to nine words, lower case, a typo here and there", "full sentences with what they were just doing", "a question, as to a colleague",
          "a vague wish that still has one sensible first step"]
NO_TOOL = ("things the same person types in the same coding agent that must NOT use the product: edits in the open repository, git, tests, SQL or shell to write, "
           "general questions. Half of them contain the product's own words")
BEYOND = "things people expect next to what the product does, but that it probably cannot do"
WRITTEN = {"type": "object", "required": ["requests"], "properties": {"requests": {"type": "array", "items": {"type": "string"}}}}
NAMES = {"type": "array", "items": {"type": "string"}}
LABELLED = {"type": "object", "required": ["labels"], "properties": {"labels": {"type": "array", "items": {
    "type": "object", "required": ["n", "first", "needed", "write", "answerable"],
    "properties": {"n": {"type": "integer"}, "first": NAMES, "needed": NAMES, "write": {"type": "boolean"}, "answerable": {"type": "boolean"}}}}}}


spent = []


def ask(prompt, schema, model):
    with tempfile.TemporaryDirectory() as folder:
        done = subprocess.run(
            ["claude", "-p", prompt, "--model", model, "--system-prompt", "You write test data. Follow the rules exactly.", "--tools", "", "--strict-mcp-config",
             "--setting-sources", "project", "--no-session-persistence", "--output-format", "json", "--json-schema", json.dumps(schema)],
            cwd=folder, capture_output=True, text=True, timeout=400, stdin=subprocess.DEVNULL)
    answer = json.loads(done.stdout)
    answer = answer[-1] if isinstance(answer, list) else answer
    spent.append(answer.get("total_cost_usd") or 0)
    if not answer.get("structured_output"):
        raise RuntimeError(f"no structured answer: {str(answer.get('result') or done.stderr)[:200]}")
    return answer["structured_output"]


def batch(number, job, kind, size, about, tools, model):
    rng = random.Random(f"{number}{job}")
    person, style = PEOPLE[(number * 3 + rng.randrange(2)) % len(PEOPLE)], STYLES[number % len(STYLES)]
    texts = ask(
        f"{about}\n\nWrite {size} requests that one person types into a coding agent that is connected to this product.\nPerson: {person}.\nJob: {job}.\nStyle: {style}.\n\n"
        "Rules: real people, not test cases. No two are the same job with other nouns. Invent believable names, IDs and dates. Each message stands alone. "
        "Never mention a tool, a function or an API, and do not explain or number the requests.", WRITTEN, model)["requests"][:size]
    listed = "\n".join(f"{n}. {t}" for n, t in enumerate(texts))
    labels = ask(
        f"{tools}\n\nRequests:\n{listed}\n\nLabel every request by its number. first: every tool that is a right FIRST call for this very request, a lookup too when the request lacks an ID that the tool needs. One to three names, no tool that only makes sense later. "
        "needed: the tools a complete answer has to use, in order. Both are empty when the request needs none of these tools, for example code, git or general questions. "
        "write: true only when the person clearly asks to create, change or delete something with these tools. answerable: false when the request wants something of this product that no tool can do; then first and needed are empty.",
        LABELLED, model)["labels"]
    rows = []
    for label in labels:
        if 0 <= label["n"] < len(texts):
            text = texts[label["n"]].strip()
            if label["needed"] and not label["first"]:
                label["first"] = label["needed"][:1]
            rows.append({"id": "q" + hashlib.sha1(text.encode()).hexdigest()[:7], "text": text, **{k: label[k] for k in ("first", "needed", "write", "answerable")}, "job": job if kind == "job" else kind})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ("--about", "--jobs", "--tools", "--out"):
        parser.add_argument(name, required=True)
    parser.add_argument("--count", type=int, default=120)
    parser.add_argument("--model", default="sonnet")
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    about, _, truth = Path(args.about).read_text().partition("\n## Tools")
    listed = json.loads(Path(args.tools).read_text())
    instructions, listed = listed.get("instructions") or "", listed["tools"]
    catalog = "\n".join(f"- {t['name']} [{'read' if (t.get('annotations') or {}).get('readOnlyHint') else 'write'}; needs: "
                        f"{', '.join((t.get('inputSchema') or {}).get('required') or []) or 'nothing'}]: {(t.get('description') or '')[:500]}" for t in listed)
    tools = f"{about}\n\nWhat the server says about itself:\n{instructions}\n\nTools of the product:\n{catalog}" + (f"\n\nWhat they really do:\n{truth}" if truth else "")
    jobs = [j.strip() for j in Path(args.jobs).read_text().splitlines() if j.strip()]
    total = args.count * 1.2  # some are dropped below
    work = []
    for job, kind, wanted in [(NO_TOOL, "no_tool", total * 0.15), (BEYOND, "beyond", total * 0.1), *((job, "job", total * 0.75 / len(jobs)) for job in jobs)]:
        while wanted > 0:
            work.append((len(work), job, kind, min(10, math.ceil(wanted))))
            wanted -= 10
    rows, dropped, names = {}, collections.Counter(), {t["name"] for t in listed}
    with cf.ThreadPoolExecutor(args.workers) as pool:
        futures = {pool.submit(batch, *w, about, tools, args.model): w for w in work}
        for future in cf.as_completed(futures):
            try:
                found = future.result()
            except Exception as exc:
                dropped["batch failed"] += futures[future][3]
                print("batch failed:", str(exc)[:200])
                continue
            for row in found:
                used, key = set(row["first"] + row["needed"]), re.sub(r"[^a-z0-9]+", " ", row["text"].lower())
                bad = ("duplicate" if key in rows else "label is not a tool" if used - names else "names a tool" if any("_" in t and t in row["text"] for t in names)
                       else "writer and labeller disagree" if (row["job"] == "no_tool" and (used or not row["answerable"])) or (row["job"] not in ("no_tool", "beyond") and row["answerable"] and not used) else None)
                if bad:
                    dropped[bad] += 1
                else:
                    rows[key] = row
    # One from each job in turn, so that cutting to --count does not empty a job.
    turns = collections.defaultdict(list)
    for row in sorted(rows.values(), key=lambda r: r["id"]):
        turns[row["job"]].append(row)
    kept = turns.pop("no_tool", [])[: round(args.count * 0.15)] + turns.pop("beyond", [])[: round(args.count * 0.1)]
    kept += [row for turn in itertools.zip_longest(*turns.values()) for row in turn if row][: args.count - len(kept)]
    kept.sort(key=lambda r: r["id"])
    Path(args.out).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in kept))
    kinds = collections.Counter("impossible" if not r["answerable"] else "tool" if r["needed"] or r["first"] else "no tool" for r in kept)
    print(f"{len(kept)} requests {dict(kinds)}, {sum(r['write'] for r in kept)} ask for a change, dropped {dict(dropped)}, ${sum(spent):.2f}. Read 20 of them, and their labels, before you use them.")
    per_job = collections.Counter(r["job"] for r in kept)
    print(*(f"{per_job[job]:4}  {job}" for job in jobs), sep="\n")


if __name__ == "__main__":
    main()
