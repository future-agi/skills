#!/usr/bin/env python3
"""Agreement between reviewers, settled verdicts, and judge against people. Standard library only.

Input: one or more JSON exports of annotation queues that share the label.

  python3 agreement.py round1.json --label "Refund policy followed" --fail Failed --skip "Cannot tell"
  python3 agreement.py round1.json split.json --label "Refund policy followed" --fail Failed \
      --skip "Cannot tell" --final expert@example.com --judge refund-judge --out settled.json

--final   email of the person who settles split items; that vote wins
--judge   name of the evaluation: a dataset column, or an evaluation stored on the trace, span or call.
          Or a file verdicts.json with {source_id: verdict}
--rename  the judge's word = the people's word, for example --rename Failed="Not resolved"; repeatable
--part    compare the judge on "tune" (two thirds) or "holdout" only. An item always stays in its part
--out     write {source_id: {verdict, basis, part, votes, notes}} for the settled items
"""
import argparse
import ast
import hashlib
import json
import math
import random
from collections import Counter, defaultdict
from datetime import datetime
from itertools import combinations
from statistics import median


def plain(value):
    """{"selected": ["Passed"]}, ["Passed"] and "Passed" are the same answer."""
    if isinstance(value, dict):
        value = next((value[k] for k in ("selected", "rating", "value", "text") if k in value), None)
    if isinstance(value, list):
        value = " + ".join(sorted(map(str, value)))
    return None if value in (None, "") else str(value)


def judged(result):
    """One judge result: True, "Passed", or the text of {"score": 1.0, "choice": "Resolved"}. "N/A" and a failed cell are no verdict."""
    if isinstance(result, bool):
        return "Passed" if result else "Failed"
    if isinstance(result, str) and result[:1] in ("{", "["):
        for read in (json.loads, ast.literal_eval):
            try:
                result = read(result)
                break
            except (ValueError, SyntaxError):
                pass
    if isinstance(result, dict) and "choice" in result:
        result = result["choice"]
    return None if result in ("N/A", "error") else plain(result)


def judge_results(item, name):
    """All results of one evaluation on an item; a trace has one for each span that was scored."""
    fields = (item.get("source") or {}).get("fields") or {}
    if name in fields:
        return [judged(fields[name])]
    found = (item.get("evals") or {}).get(name) or []
    return [judged(e.get("score")) for e in (found if isinstance(found, list) else [found]) if not e.get("error")]


def part(key):
    return "tune" if int(hashlib.sha256(key.encode()).hexdigest(), 16) % 3 else "holdout"


def kappa(pairs):
    """Cohen's kappa, or None when only one answer was used: there is nothing to correct for."""
    n = len(pairs)
    left, right = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    chance = sum(left[c] * right[c] for c in left) / (n * n) if n else 1
    return None if chance >= 1 else (sum(a == b for a, b in pairs) / n - chance) / (1 - chance)


def kappa_range(pairs, draws=1000):
    """95% bootstrap interval as text. Resamples without a kappa (one answer only) are left out."""
    pick = random.Random(0)
    found = sorted(k for k in (kappa(pick.choices(pairs, k=len(pairs))) for _ in range(draws)) if k is not None)
    if len(found) < draws * 0.9:
        return ", too few differing answers for an interval"
    return f" (95% interval {found[int(len(found) * 0.025)]:.2f} to {found[int(len(found) * 0.975)]:.2f})"


def share(hit, total, z=1.96):
    """hit/total with its 95% Wilson interval."""
    if not total:
        return "no cases"
    p, d = hit / total, 1 + z * z / total
    mid = (p + z * z / (2 * total)) / d
    half = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / d
    return f"{hit}/{total} = {p:.0%} (95% interval {max(0, mid - half):.0%} to {min(1, mid + half):.0%})"


def show(value):
    return "not defined (only one answer was used)" if value is None else f"{value:.2f}"


def compare_judge(args, settled, judge, mixed):
    rows = [(s["verdict"], judge.get(k), k) for k, s in settled.items()
            if s["verdict"] not in args.skip and args.part in (None, s["part"])]
    both = [(h, j, k) for h, j, k in rows if j]
    where = f" in {args.part}" if args.part else ""
    print(f"\nJudge against settled verdicts{where}: {len(both)} items, {len(rows) - len(both)} without a judge verdict")
    if mixed:
        print(f"  {mixed} items have several different judge results" + (f": {args.fail} counts" if args.fail else ", left out"))
    people, machine = {h for h, _, _ in both} | {args.fail}, {j for _, j, _ in both}
    if both and not machine & people:
        raise SystemExit(f"  Stopped: the judge says {sorted(machine)[:5]}, people say {sorted(people - {None})}. Translate with "
                         "--rename. For a numeric score agree on a limit first and pass --judge verdicts.json.")
    if machine - people:
        print(f"  Warning: no person said {sorted(machine - people)[:5]}. Different words count as disagreement. "
              "An error text is a judge call that failed: run it again.")
    verdicts = [(h, j) for h, j, _ in both]
    for (h, j), n in sorted(Counter(verdicts).items()):
        print(f"  person {h}, judge {j}: {n}")
    print(f"  kappa {show(kappa(verdicts))}{kappa_range(verdicts) if kappa(verdicts) is not None else ''}")
    if args.fail:
        hit = sum(h == j == args.fail for h, j, _ in both)
        print(f"  failures the judge catches (recall): {share(hit, sum(h == args.fail for h, _, _ in both))}")
        print(f"  judge failures that are real (precision): {share(hit, sum(j == args.fail for _, j, _ in both))}")
    if args.part == "holdout":
        print("  The differing items are not listed: a rubric that was fixed on them is not tested by them.")
        return
    for h, j, k in both:
        if h != j:
            print(f"  {k}: person {h}, judge {j}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("exports", nargs="+")
    ap.add_argument("--label", required=True)
    ap.add_argument("--fail", help="the answer that means a failure")
    ap.add_argument("--skip", action="append", default=[], help="an answer that is no verdict; repeatable")
    ap.add_argument("--final")
    ap.add_argument("--judge")
    ap.add_argument("--rename", action="append", default=[], metavar="JUDGE=PEOPLE")
    ap.add_argument("--part", choices=["tune", "holdout"])
    ap.add_argument("--out")
    args = ap.parse_args()
    words = dict(pair.split("=", 1) for pair in args.rename)

    votes, notes, times, results = defaultdict(dict), {}, defaultdict(list), {}
    sources, unlabeled, seen = Counter(), 0, set()
    from_file = bool(args.judge) and args.judge.endswith(".json")
    if from_file:
        with open(args.judge) as handle:
            results = {k: [judged(v)] for k, v in json.load(handle).items()}
    for path in args.exports:
        with open(path) as handle:
            body = json.load(handle)
        for item in body["result"] if isinstance(body, dict) else body:
            key = item["source_id"]
            seen.add(key)
            if args.judge and not from_file:
                results[key] = judge_results(item, args.judge) or results.get(key, [])
            mine = [a for a in item["annotations"] if a["label_name"] == args.label]
            unlabeled += not mine
            for a in sorted(mine, key=lambda a: a["updated_at"] or a["created_at"]):
                sources[a["score_source"]] += 1
                person, answer = a.get("annotator_email") or a.get("annotator_id") or a.get("annotator"), plain(a["value"])
                if a["score_source"] != "human" or not person or not answer:
                    continue
                votes[key][person] = answer
                notes[key, person] = a["notes"] or ""
                times[person].append(a["created_at"])
    if not sources:
        raise SystemExit(f'No answer for the label "{args.label}" in {", ".join(args.exports)}. Check the spelling.')

    print(f"Items: {len(seen)}. Without an answer for this label: {unlabeled}. Answers by origin: {dict(sources)}.")
    if set(sources) - {"human"}:
        print("Only origin 'human' is counted below.")

    used = {answer for people in votes.values() for answer in people.values()}
    for flag, given in [("--fail", [args.fail] if args.fail else []), ("--skip", args.skip)]:
        for answer in set(given) - used:
            print(f'WARNING: nobody answered "{answer}" ({flag}). Answers in the file: {sorted(used)}. Check the spelling.')
    if args.final and not any(args.final in people for people in votes.values()):
        raise SystemExit(f"Stopped: no human answer from {args.final} (--final). Answers came from: "
                         f"{sorted({p for people in votes.values() for p in people})}")

    print("\nReviewers")
    by_person = defaultdict(list)
    for people in votes.values():
        for person, answer in people.items():
            by_person[person].append(answer)
    for person, answers in sorted(by_person.items()):
        stamps = sorted(datetime.fromisoformat(t.replace("Z", "+00:00")) for t in times[person])
        gaps = [(b - a).total_seconds() for a, b in zip(stamps, stamps[1:])]
        pace = f", median {median(gaps):.0f} s between answers" if gaps else ""
        print(f"  {person}: {len(answers)} answers {dict(Counter(answers))}{pace}")

    print("\nReviewer against reviewer, on the same items")
    raters = {k: {p: a for p, a in v.items() if p != args.final} for k, v in votes.items()}
    pairs = defaultdict(list)
    for people in raters.values():
        for a, b in combinations(sorted(people), 2):
            pairs[f"{a} and {b}"].append((people[a], people[b]))
    lines = [(name, both, kappa(both), kappa_range(both)) for name, both in sorted(pairs.items())]
    if len(pairs) > 1:
        every = [pair for both in pairs.values() for pair in both]
        lines.append(("All pairs together", every, kappa(every + [(b, a) for a, b in every]), ""))
    for name, both, value, spread in lines:
        print(f"  {name}: same answer on {share(sum(x == y for x, y in both), len(both))}, kappa {show(value)}{'' if value is None else spread}")
        if args.fail:
            either = sum(args.fail in pair for pair in both)
            print(f"    either said {args.fail}: {either}, both said it: {sum(x == y == args.fail for x, y in both)}")
    if not pairs:
        print("  No item has two human answers: agreement is unknown.")

    settled, split = {}, []
    for key, people in votes.items():
        count = Counter(raters[key].values())
        top = count.most_common(1)
        if args.final in people:
            verdict, basis = people[args.final], "settled by the final person"
        elif top and top[0][1] * 2 > sum(count.values()):
            verdict, basis = top[0][0], {1: "one reviewer"}.get(sum(count.values()), f"{top[0][1]} of {sum(count.values())} reviewers")
        else:
            split.append(key)
            continue
        settled[key] = {"verdict": verdict, "basis": basis, "part": part(key), "votes": people,
                        "notes": {p: notes[key, p] for p in people if notes[key, p]}}
    disagree = [k for k, people in raters.items() if len(set(people.values())) > 1]
    print(f"\nItems where reviewers differ: {len(disagree)}")
    for key in disagree:
        print(f"  {key} [{part(key)}]: " + "; ".join(f"{p} = {a}" + (f' ("{notes[key, p]}")' if notes[key, p] else "") for p, a in sorted(raters[key].items())))
    print(f"\nSettled: {len(settled)} {dict(Counter(s['verdict'] for s in settled.values()))}. Still split: {len(split)}.")
    print(f"  by basis: {dict(Counter(s['basis'] for s in settled.values()))}")
    if args.fail:
        print(f"  {args.fail} by part: {dict(Counter(s['part'] for s in settled.values() if s['verdict'] == args.fail))}")

    if args.judge:
        judge, mixed = {}, 0
        for key, found in results.items():
            found = {words.get(v, v) for v in found if v}
            mixed += len(found) > 1
            judge[key] = args.fail if args.fail in found else found.pop() if len(found) == 1 else None
        if any(judge.values()):
            compare_judge(args, settled, judge, mixed)
        else:
            names = {n for i in (body["result"] if isinstance(body, dict) else body)
                     for n in [*((i.get("source") or {}).get("fields") or {}), *(i.get("evals") or {})]}
            print(f'\nNo judge verdict under "{args.judge}". Names in the export: {sorted(names)}')

    if args.out:
        with open(args.out, "w") as handle:
            json.dump(settled, handle, indent=2)
        print(f"\nWrote {len(settled)} settled verdicts to {args.out}")


if __name__ == "__main__":
    main()
