---
name: futureagi-agent-improvement
description: Improve an agent end to end with Future AGI - from failures to dataset, evals, fix, experiment and release gate. Use to fix recurring failures, make an agent better over several steps, build an eval-driven loop, or optimize a prompt against real data.
---

# Agent improvement loop

This is the complete loop from "production is misbehaving" to "fixed, proven, and watched". Every step produces an artifact the next step consumes, and the source of truth is real traffic rather than hand-written examples.

```
traces → failure taxonomy → regression dataset → evaluators (validated) → baseline
      → fix (prompt / tools / logic / optimizer) → experiment + simulation → gate → ship
      → online eval + alert → new failures flow back into the dataset
```

**Another job?** Load that skill instead, if it is installed - only the reason for a failure: `futureagi-investigate`; an automatic fix by the platform: `futureagi-epoch-auto-fix`; only a cheaper or faster app: `futureagi-reduce-cost`.

<!-- BEGIN shared/ground-rules.md (edit there, then run scripts/sync_shared.py) -->
## Ground rules

- **Installed code beats this skill, and this skill beats stale docs.** Before writing code against a Future AGI SDK, confirm the names against the installed package (import it, read `help()`), or fetch the current docs page. `references/platform.md` explains how.
- **Retired packages.** `ai-evaluation`, `agent-opt` and `agent-simulate` are retired. Install `agent-learning-kit` instead; it keeps the same `fi.evals`, `fi.opt` and `fi.simulate` imports. Many docs pages still show the old `pip install` lines, so translate them rather than copying them.
- **One `fi` distribution per environment.** `futureagi` (prompts, datasets, knowledge bases, annotation queues) and `agent-learning-kit` (evals, Protect, simulate, optimize) both install into the `fi` package. Up to `agent-learning-kit` 0.3.8 they overwrite each other's files, so one of them breaks; from 0.3.9 on they share none. Keep them in separate environments (for example the app and the eval/CI job), or use the MCP server or REST API for the other side.
- **Secrets stay out of the transcript.** Credentials are `FI_API_KEY` and `FI_SECRET_KEY`, and `FI_BASE_URL` is needed only for self-hosted instances. Check whether a key is set by name (`[ -n "$FI_API_KEY" ]`, or grep env files for the variable name). Never print a value, read one back, or ask the user to paste one into chat.
- **Data access order.** Use the Future AGI MCP tools when they're connected (call `whoami` first to confirm the org and workspace). Fall back to the SDK, then to the REST API.
- **Spend and shared state need a yes.** Get explicit approval before anything that uses model credits or changes what teammates see: running evals, prompts, simulations or optimizations; turning on continuous eval tasks; creating, updating or deleting shared objects.
- **Evidence over anecdote.** Count before concluding, state the time window, and link every object you create or cite.
<!-- END shared/ground-rules.md -->

## Use case specific references

- running prompt optimization (on the platform, or locally with `fi.opt`), choosing an optimizer, and reviewing what it produces: [references/optimize.md](references/optimize.md)
- the loop's artifact checklist and the final report template: [references/loop-checklist.md](references/loop-checklist.md)
- credentials, MCP/SDK/REST access, packages, docs access: [references/platform.md](references/platform.md)

## Prerequisites

The app sends traces to a Future AGI Observe project. If it doesn't, do the `futureagi-tracing` workflow first; the loop can't start without real traffic. The MCP server makes every step faster. If it isn't connected, offer the setup from the `futureagi` skill.

## Workflow

### 1. Pick one narrow, scoreable behavior

Don't try to improve "the agent". Pick one decision point that's visible in traces and cheap to replay. For example: the first tool the agent calls, the arguments to one tool, a routing or classification decision, whether it holds one policy, or the final answer for one intent. Locate the files that control it (system prompt, tool schema and description, routing code). Those are what the loop will change.

### 2. Mine real failures

Start from evidence, not intuition about the prompt. In order of preference:

- error clusters for the project (`list_error_clusters`, then `get_error_cluster_overview` with `rep_limit: 3`)
- traces with low online-eval scores, negative user feedback, retries, escalations or tool errors (`search_traces` with filters)
- a failure analysis over a sample, when neither of those exists (the `futureagi-investigate` skill's failure-analysis reference)

Read at least 10 failing examples end to end. Build a small **taxonomy** of 3 to 7 named failure modes, each with a definition, example trace IDs and an estimated share of traffic. Confirm it with the user. This is the most important human checkpoint in the loop.

### 3. Freeze a regression dataset

Create a dataset (`create_dataset`, `create_dataset_column`, `add_dataset_rows`) holding the failing cases for each mode, plus a sample of passing traffic so fixes can't quietly break normal cases. Include the inputs and context the agent actually had, an expected outcome or reference where you can state one, and `failure_mode` and `source_trace_id` columns. Aim for 20 to 50 rows per top mode. Show the user the column mapping before writing.

### 4. Write evaluators that codify the taxonomy

Write one evaluator per failure mode: deterministic where possible, otherwise a narrow judge. Before you trust a judge, check it against examples labeled by people (the `futureagi-human-review` skill, or the judge-calibration reference of `futureagi-evals`). The taxonomy examples that the user judged are a first check; your own labels don't count as human ones.

### 5. Measure the baseline

First replay the **current** prompt or agent on the frozen inputs and store its outputs. Evaluating the dataset alone only scores whatever outputs are already there. For platform prompts, use `add_dataset_prompt`; otherwise use the app's own runner. Then attach and run the evaluators (`configure_dataset_evaluation`, then `run_dataset_evals`). Alternatively, use a baseline experiment arm, which generates and scores the outputs in one step. Get approval first. Record the per-mode pass rates and the completed-versus-errored counts. Every later claim is relative to this.

### 6. Fix the layer that's actually broken

Match the fix to the failure mode's layer:

| Layer | Fix |
| --- | --- |
| Prompt | A targeted edit, as a new prompt version (the `futureagi-prompts` skill), or an optimizer search ([references/optimize.md](references/optimize.md)) when you have a dataset and a trusted evaluator |
| Tool schema or description | Sharpen when to call the tool and what its arguments mean. Wrong tool choice is usually a description problem |
| Retrieval or knowledge | Fix chunking, filters or the source; don't paper over it in the prompt |
| Logic or policy | Fix code paths, or add guards (Protect / gateway rules for safety classes). If the failure is an attack, test the fix with the `futureagi-red-team` skill |
| Model or routing | Try a different model or route as an experiment arm. Don't swap it blindly. If the goal is a lower bill, use the `futureagi-reduce-cost` skill |

Change one layer at a time, so the next step can attribute the result.

### 7. Prove it

- **Experiment**: baseline versus candidate on the same dataset, the same evaluators and the same model settings (`create_experiment`). The target modes should improve, and nothing else should regress. Read the rows that flipped from pass to fail.
- **Simulation**, for conversational agents: run the scenarios built from the failure modes against both versions (the `futureagi-simulate` skill).
- If the margin is within run-to-run noise, re-run, or call it inconclusive.

### 8. Gate, ship, watch

- Add the regression dataset and evaluators to CI (the `futureagi-evals` skill's CI gates reference), so the fix can't silently regress.
- Ship with the user's approval. For prompts, that means a label move.
- Turn on an online eval task for the target modes, with an alert (the `futureagi-monitoring` skill).
- Compare the same production metric over matching windows before and after the change.

### 9. Close the loop

New failing traces from the online eval feed back into the dataset, which grows with every round. Report using the template in [references/loop-checklist.md](references/loop-checklist.md): modes, baseline, candidate, deltas with counts, what shipped, and what's watching it.

## Rules

- **Offline before online.** Don't push online evaluators or alerts for a mode until its offline evaluator agrees with humans.
- **Don't overfit the dataset.** Hold out about 20% of the rows for the final comparison when an optimizer or many hand iterations were involved.
- **Keep the losers.** Record every candidate you tried. "We tried 6 prompts and kept the best" is part of the evidence.
- **The user owns the taxonomy and the ship decision.** You do the rest: queries, dataset building, runs, analysis.
