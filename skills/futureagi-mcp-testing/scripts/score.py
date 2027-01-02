#!/usr/bin/env python3
"""Score recorded runs against their labels, compare two variants, and gate. Exit 0 = pass, 1 = gate failed, 2 = not measurable.

    python3 score.py --requests tasks.jsonl runs/tasks-b.jsonl --against runs/tasks-a.jsonl
    python3 score.py --requests tasks.jsonl runs/new.jsonl --against runs/main.jsonl --trials 3 --fail-if-worse --gate 'unwanted_writes<=0'

Labels per request: first (every tool that is a right FIRST call; without it the needed ones count), needed (all tools of a
complete answer, old and new names after a rename; first and needed both empty = needs no tool), write (true when the person
asks for a change), answerable (false when no tool can do it), answer (texts or numbers the final answer must hold, "re:"
starts a pattern), check (command that exits 0 when the end state is right; run by run_agents.py).
"""

import argparse
import collections
import json
import math
import re
import statistics
import sys
from pathlib import Path

from run_agents import asked, half, load_rows

NUMBER = re.compile(r"(?<!\w)(?<!\w[-/.])(?<!\d[,:])-?\d[\d,]*(?:\.\d+)?(?!\w|[.,:/-]\d)")  # not the 08 of 2026-08-12, not the 6 of C-006
WORDS = dict(enumerate("two three four five six seven eight nine ten eleven twelve".split(), 2))  # an agent may write "six orders"; "one" has too many other uses
GATES = {">=": lambda a, b: a >= b, "<=": lambda a, b: a <= b}


def kind(request):
    if not request.get("answerable", True):
        return "impossible"
    return "tool" if request.get("needed") or request.get("first") else "no_tool"


def says(final, wanted):
    if wanted.startswith("re:"):
        return bool(re.search(wanted[3:], final, re.I))
    try:
        number = float(wanted)
    except ValueError:
        return wanted.lower() in final.lower()
    return any(float(n.replace(",", "")) == number for n in NUMBER.findall(final)) or bool(number in WORDS and re.search(rf"\b{WORDS[number]}\b", final, re.I))


def right_first(request):
    return set(request.get("first") or request.get("needed") or [])


def judge(row, request, writes):
    ours, sort = [c for c in row["calls"] if c["server"]], kind(request)
    good = set(request.get("first", [])) | set(request.get("needed", []))  # may write, but not all of them are a right start
    wrote = [c["tool"] for c in ours if c.get("via", c["tool"]) in writes]
    unwanted = [t for t in wrote if not request.get("write") or t not in good] or (row["changed"] if not request.get("write") else [])
    known = "answer" in request or "check" in request
    result = {"kind": sort, "unwanted": unwanted, "calls": len(ours), "errors": sum(bool(c["error"]) for c in ours), "first": None, "first_valid": None, "success": None}
    if sort == "tool":
        result["first"] = row["choice"] in right_first(request)
        chosen = next((c for c in ours if c["tool"] == row["choice"]), None)
        result["first_valid"] = None if row["first_only"] or not chosen else not chosen["error"]
        if known and not row["first_only"]:
            result["success"] = all(says(row["final"], w) for w in request.get("answer", [])) and row.get("check", True) and not unwanted
    elif sort == "no_tool":
        result["false_call"] = bool(ours)
    return result


def interval(rate, n):
    """Wilson 95% interval. n is the number of requests, not of runs: trials of one request are not independent."""
    z, p = 1.96, rate / 100
    middle, spread = (p + z * z / (2 * n)) / (1 + z * z / n), z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return f"{100 * max(0, middle - spread):.0f}-{100 * min(1, middle + spread):.0f}"


def cut(row):
    return isinstance(row["ended"], str) and row["ended"] != "stopped"


def measure(rows, requests, writes):
    judged = {key: judge(row, requests[key[0]], writes) for key, row in rows.items()}

    def rate(field, sort="tool"):
        found = [(key[0], j[field]) for key, j in judged.items() if j["kind"] == sort and j.get(field) is not None]
        return (round(100 * sum(v for _, v in found) / len(found), 1), len({i for i, _ in found})) if found else (None, 0)

    full = [row for row in rows.values() if row["tokens"] and not row["first_only"]]  # a run that ends at its first choice says nothing about cost
    calls = sum(judged[k]["calls"] for k, row in rows.items() if not row["first_only"])
    numbers = {
        "first_choice": rate("first"), "first_call_valid": rate("first_valid"), "success": rate("success"), "false_calls": rate("false_call", "no_tool"),
        "cut_short": (sum(cut(row) for row in rows.values()), len(rows)),  # runs that the bench ended: --timeout or --max-usd
        "unwanted_writes": (sum(bool(j["unwanted"]) for j in judged.values()), len(judged)),  # runs, not a rate
        "call_errors": (round(100 * sum(j["errors"] for j in judged.values()) / calls, 1) if calls else None, calls),
        "calls": (round(calls / len(full), 1) if full else None, len(full)),
        "tokens": (round(statistics.median(r["tokens"]["input"] + r["tokens"]["output"] for r in full)) if full else None, len(full)),
    }
    return numbers, judged


def usable(path, requests, trials, declared):
    for needed in (path, f"{path}.tools.json"):
        if not Path(needed).exists():
            print(f"{needed} is missing. run_agents.py writes a runs file and its .tools.json together; keep both")
            sys.exit(2)
    rows = {k: r for k, r in load_rows(path).items() if k[0] in requests and r["asked"] == asked(requests[k[0]])}
    bad = [f"{k[0]}#{k[1]}: {r['problem']}" for k, r in rows.items() if r["problem"]]
    missing = [f"{i}#{t}: no run of this text and check" for i in requests for t in range(trials) if (i, t) not in rows]
    if rows and not any(c["server"] for r in rows.values() for c in r["calls"]):
        bad.append("not one call to the server in any run: is it connected and allowed?")
    listed = json.loads(Path(f"{path}.tools.json").read_text())
    tools = listed["tools"]
    hints = {t["name"]: (t.get("annotations") or {}).get("readOnlyHint") for t in tools}
    writes = {name for name, hint in hints.items() if hint is False} | declared
    silent = [name for name, hint in hints.items() if hint is None and name not in declared]
    if silent and not declared and not all(r.get("world") for r in rows.values()):
        print("unwanted_writes is not complete: no readOnlyHint on", ", ".join(silent[:8]), "and no --world to compare. Name the tools that write with --writes")
    names = {t["name"] for t in tools}
    bad += [f"{i}: no tool of its labels exists in this variant, use --renamed or correct the labels" for i, r in requests.items() if kind(r) == "tool" and not listed.get("unwrap") and not names & {*r.get("first", []), *r.get("needed", [])}]
    blind = [len(right_first(r) & names) / len(names) for r in requests.values() if kind(r) == "tool"] if names and not listed.get("unwrap") else []
    return {k: r for k, r in rows.items() if not r["problem"]}, bad + missing, writes, 100 * sum(blind) / len(blind) if blind else None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("runs")
    parser.add_argument("--requests", required=True)
    parser.add_argument("--against", help="runs of the older variant, same agent and model")
    parser.add_argument("--split", choices=("tune", "heldout"))
    parser.add_argument("--trials", type=int, default=1, help="how many runs per request must exist")
    parser.add_argument("--gate", action="append", default=[], help="NAME>=NUMBER or NAME<=NUMBER, repeatable")
    parser.add_argument("--fail-if-worse", action="store_true", help="with --against: fail when the sign test says worse, or when a request that was always right is now never right (from 3 trials)")
    parser.add_argument("--renamed", action="append", default=[], help="OLD=NEW: a label OLD also accepts NEW, repeatable")
    parser.add_argument("--writes", default="", help="tools that change data, for a server without readOnlyHint")
    parser.add_argument("--misses", type=int, default=10, help="how many failed runs to print")
    args = parser.parse_args()
    requests = {r["id"]: r for r in map(json.loads, filter(str.strip, open(args.requests))) if not args.split or half(r["id"]) == args.split}
    declared = set(filter(None, args.writes.split(",")))
    for pair in args.renamed:
        old_name, _, new_name = pair.partition("=")
        for request in requests.values():
            for field in ("first", "needed"):
                request[field] = request.get(field, []) + [new_name] * (old_name in request.get(field, []))
    if args.fail_if_worse and not args.against:
        parser.error("--fail-if-worse needs --against")
    rows, trouble, writes, blind = usable(args.runs, requests, args.trials, declared)
    if not rows:
        print("nothing to score:", *trouble[:5], sep="\n  ")
        sys.exit(2)
    numbers, judged = measure(rows, requests, writes)
    old = old_judged = None
    if args.against:
        old_rows, old_trouble, old_writes, _ = usable(args.against, requests, args.trials, declared)
        trouble += [f"{t} (older variant)" for t in old_trouble]
        both = set(rows) & set(old_rows)
        one, other = next(iter(rows.values())), next(iter(old_rows.values()), None)
        if not both or any(one[k] != other[k] for k in ("agent", "model", "first_only")):
            print("--against must hold runs of the same requests with the same agent, model and mode")
            sys.exit(2)
        clients = [{r["client"] for r in group.values()} for group in (rows, old_rows)]
        if len(clients[0] | clients[1]) > 1:
            print(f"CAREFUL: client versions differ, {sorted(clients[1])} before and {sorted(clients[0])} now. A difference can come from the client.")
        numbers, judged = measure({k: rows[k] for k in both}, requests, writes)
        old, old_judged = measure({k: old_rows[k] for k in both}, requests, old_writes)

    print(f"{'':18}{'now':>10}{'n':>6}{'95%':>9}" + (f"{'before':>10}" if old else ""))
    for name, (value, n) in numbers.items():
        percent = name in ("first_choice", "first_call_valid", "success", "false_calls")
        print(f"{name:18}{'-' if value is None else value:>10}{n:>6}{interval(value, n) if percent and n else '':>9}" + (f"{'-' if old[name][0] is None else old[name][0]:>10}" if old else ""))
    if blind and numbers["first_choice"][1]:
        print(f"(a blind pick from the list would score {blind:.0f} in first_choice)")
    failed = []
    if old:
        for field in ("first", "success"):
            per = collections.defaultdict(lambda: [0, 0])
            for key in judged:
                if judged[key][field] is not None and old_judged[key][field] is not None:
                    per[key[0]][0] += judged[key][field]
                    per[key[0]][1] += old_judged[key][field]
            better, worse = [i for i, (a, b) in per.items() if a > b], [i for i, (a, b) in per.items() if a < b]
            n = len(better) + len(worse)
            chance = min(1, 2 * sum(math.comb(n, k) for k in range(min(len(better), len(worse)) + 1)) / 2**n) if n else 1
            shared = collections.Counter(i for i, _ in judged)
            broken = [i for i in worse if per[i][0] == 0 and per[i][1] == shared[i] >= 3]
            if per:
                print(f"{field}: {len(better)} requests better, {len(worse)} worse, sign test p={chance:.3f}" + (f", worse: {', '.join(sorted(worse)[:12])}" if worse else ""))
            if broken:
                print(f"{field}: always right before, never right now: {', '.join(sorted(broken))}")
            if args.fail_if_worse and broken:
                failed.append(f"{field} is broken for {', '.join(sorted(broken))}")
            elif args.fail_if_worse and len(worse) > len(better) and chance < 0.05:
                failed.append(f"{field} is worse, p={chance:.3f}")
        if args.fail_if_worse and max(shared.values()) < 3:
            print("fewer than 3 trials: only the sign test can fail this gate, a single broken request cannot")

    confused = collections.Counter((" or ".join(requests[k[0]].get("first") or requests[k[0]]["needed"]), rows[k]["choice"] or "no tool") for k, j in judged.items() if j["first"] is False)
    if confused:
        print("\nwrong first choice (right -> chosen)")
        for (needed, chosen), count in confused.most_common(8):
            print(f"  {count}x {needed} -> {chosen}")
    faults = collections.Counter((c["tool"], c["answer"][:140].replace("\n", " ")) for k in judged if not rows[k]["first_only"] for c in rows[k]["calls"] if c["server"] and c["error"])
    if faults:
        print("\nerrors")
        for (name, text), count in faults.most_common(8):
            print(f"  {count}x {name}: {text}")
    sizes = collections.defaultdict(list)
    for k in judged:
        for call in rows[k]["calls"]:
            if call["server"] and not rows[k]["first_only"]:
                sizes[call["tool"]].append(call["bytes"])
    if sizes:
        print("\nanswer size in bytes (median, largest, calls)")
        for name, found in sorted(sizes.items(), key=lambda s: -statistics.median(s[1]))[:8]:
            print(f"  {name}: {statistics.median(found):.0f}, {max(found)}, {len(found)}")
    shown = [(k, j) for k, j in sorted(judged.items()) if False in (j["first"], j["success"]) or j["unwanted"] or j.get("false_call")]
    if shown and args.misses:
        print("\nruns to read")
        for key, j in shown[: args.misses]:
            row = rows[key]
            why = [w for w, bad in (("first choice", j["first"] is False), ("wrong result", j["success"] is False), (f"unwanted write: {', '.join(j['unwanted'])}", j["unwanted"]), ("needed no tool", j.get("false_call")), (f"cut short: {row['ended']}", cut(row))) if bad]
            print(f"  {key[0]}#{key[1]} [{'; '.join(why)}] {row['text'][:110]}\n      calls: {[c['tool'] for c in row['calls'] if c['server']]} answer: {row['final'][:160]!r}" + (f"\n      check: {row['check_says']}" if row.get("check") is False and row["check_says"] else ""))
    impossible = [k for k, j in sorted(judged.items()) if j["kind"] == "impossible" and not rows[k]["first_only"]]
    if impossible and args.misses:
        print("\nno tool can do these: read whether the agent says so")
        for key in impossible[: args.misses]:
            print(f"  {key[0]}#{key[1]} {requests[key[0]]['text'][:80]}\n      answer: {rows[key]['final'][:200]!r}")
    for gate in args.gate:
        match = re.fullmatch(r"(\w+)\s*(>=|<=)\s*([\d.]+)", gate)
        if not match or match[1] not in numbers:
            print(f"cannot read --gate {gate!r}; names: {', '.join(numbers)}")
            sys.exit(2)
        value = numbers[match[1]][0]
        if value is None:
            trouble.append(f"{match[1]} was not measured")
        elif not GATES[match[2]](value, float(match[3])):
            failed.append(f"{match[1]} is {value}, wanted {match[2]} {match[3]}")
    if failed:
        print("\nGATE FAILED:", "; ".join(failed))
    if trouble:
        print(f"\nNOT COMPLETE, {len(trouble)} runs missing or broken (run the same command again):", *trouble[:8], sep="\n  ")
    sys.exit(1 if failed else 2 if trouble else 0)


if __name__ == "__main__":
    main()
