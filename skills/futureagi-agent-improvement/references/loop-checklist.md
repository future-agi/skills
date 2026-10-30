---
name: futureagi-improvement-loop-checklist
description: Artifact checklist for one round of the agent improvement loop, and the report template to hand the user.
---

# Loop checklist and report

## Artifacts per round

Each round should leave these behind, linked:

- [ ] **Target behavior**: one sentence, plus the files that control it
- [ ] **Failure taxonomy**: modes, definitions, example trace IDs, share of traffic (confirmed by the user)
- [ ] **Regression dataset**: the failing cases per mode plus a passing sample, with `failure_mode` and `source_trace_id` columns
- [ ] **Evaluators**: one per mode, each with its agreement against human labels recorded
- [ ] **Baseline**: per-mode pass rates with completed and errored counts
- [ ] **Candidates**: every version tried, with scores (losers included)
- [ ] **Proof**: an experiment (and a simulation, if conversational) of baseline versus winner on the same rows and the held-out rows
- [ ] **Gate**: a CI job referencing the dataset and evaluators
- [ ] **Watch**: an online eval task (sampling rate noted) plus an alert rule
- [ ] **Before and after**: the same production metric over matching windows once the change ships

## Report template

```markdown
## <Target behavior>: round <n>

**Result:** <one sentence: what improved, by how much, on how many rows. Or "inconclusive" and why.>

| Failure mode | Share of traffic | Baseline | Candidate | Change | Rows |
| --- | --- | --- | --- | --- | --- |

- Regressions checked: <passing-sample result; any pass→fail rows and why>
- Held-out check: <search score versus holdout score>
- What changed: <prompt vN→vM / tool description / code>, link
- Candidates tried: <n>, losers linked
- Shipped: <yes or no, label moved, date>. Gate: <CI job>. Watching: <eval task, alert>
- Next: <the remaining top failure mode, or new modes seen online>
```

State claims at the strength the evidence supports. With 40 rows per mode, "12 → 31 of 40 passing" is better than "+47.5%".
