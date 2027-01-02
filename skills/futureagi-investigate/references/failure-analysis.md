---
name: futureagi-failure-analysis
description: Build a failure taxonomy from raw traces when the error feed is empty or misses the problem - sample, open-code, cluster, label, and decide what to fix.
---

# Failure analysis from traces

Use this when there are no useful error clusters, when the failure is about quality rather than errors (wrong answers, policy slips, bad tone), or when the user asks to "review my traces".

## 1. Sample on purpose

Pull 50 to 100 traces from one project and one recent window. Mix them:

- About half where a failure is likely: user thumbs-down, low eval scores, escalations, retries, long sessions, tool errors (`status` = error).
- About half picked at random, so the taxonomy isn't built only from the obvious failures.

Record how you sampled. If tracing captures the user's feedback or an outcome signal, use that first. It's the most honest label available.

## 2. Open-code: describe, don't diagnose

For each trace, write one or two lines on what went wrong, in behavioral terms: "quoted a refund window of 60 days; policy says 30", "called `search` three times with the same query", "answered in English to a Spanish user". Don't name root causes yet.

The user's own judgment counts most here. Offer to put the sample in an annotation queue (the `futureagi-human-review` skill) so domain experts write the notes. Show your own observations in the chat, never as answers in the queue: those are stored as human labels.

## 3. Cluster into failure modes

Group the notes into 5 to 10 named modes, each with a one-line definition and 2 or 3 example trace IDs. Merge near-duplicates. Keep the unclear cases as their own group rather than forcing them into a mode.

## 4. Count and rank

Label every sampled trace with its modes (a trace can have several), then rank:

| Mode | Count in sample | Est. share of traffic | Severity | Fix layer |
| --- | --- | --- | --- | --- |

Estimate the share only from the random half of the sample, never the biased half. Check the top modes at scale with a count (the `futureagi-sql-analytics` skill) or a quick online eval over a historical window, after approval.

## 5. Decide what to fix and how to measure it

For each top mode, pick both:

- **The fix**: a prompt rule, a tool description, retrieval, code, or a guardrail. Be specific.
- **The measure**: a deterministic check where one exists, otherwise an evaluator. That evaluator becomes a metric in the `futureagi-evals` workflow, and the labeled traces become its first test set.

Hand off to the `futureagi-agent-improvement` skill when the user wants the full loop: dataset, evaluators, an optimization or prompt fix, simulation, then a gate.
