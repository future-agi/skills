---
name: futureagi-online-evals
description: Score production traces with eval tasks (continuous or historical backfill) and check the task is scoring the right spans.
---

# Online evals on traces

Online evals attach an eval to traced production traffic. They need traces in a Future AGI project first; if there aren't any, set up tracing (the `futureagi-tracing` skill). Docs: https://docs.futureagi.com/docs/observe/guides/setup-evals

## Objects

- **Eval template**: the evaluator definition, either built-in or custom.
- **Eval config**: a template bound to a project, with a `mapping` from template inputs to span fields. List them with `list_eval_configs`; create one with `create_eval_config`.
- **Eval task**: which rows to score (`row_type` of `spans`, `traces`, `sessions` or `voiceCalls`, plus `filters`), how many (`sampling_rate` as a percentage from 1 to 100, and `spans_limit`), and when (`run_type`: `historical` for a one-off backfill over a time window, `continuous` for new traffic).

## Workflow

1. **Pick the target rows.** `search_traces` and `list_spans` show you the real span names and `observation_type` values (`llm`, `tool`, `chain`, `retriever`, `agent`, ...). Choose the narrowest set that contains the behavior. For example, score only the `llm` spans of the `answer` step, not every span. Scoring the wrong spans is the most common silent failure.
2. **Check the mapping.** Open 2 or 3 matching spans with `get_span` (`get_trace` shows only shortened texts) and confirm that the fields you'll map (input, output, context) actually hold the content. With OpenTelemetry instrumentation, the root span is often empty and the content sits on a child `llm` span.
3. **Create the config.** Call `create_eval_config` with `eval_template` (template UUID), `project` (project UUID) and `mapping`. Name it after what it measures.
4. **Backfill before going live.** Create a `historical` task over a recent window with a small `spans_limit` (100 to 500). Read the scores and reasons and spot-check them against the spans. This is your calibration pass. Ask the user before running it, because it costs credits.
5. **Go continuous.** Create the `continuous` task with a `sampling_rate` sized to the cost. The budget sets the highest rate and noise the lowest: with 100 scores in a window, a 95% pass rate moves by about ±4 points by chance. Run code checks for safety or PII on 100%. Confirm the expected daily volume and cost with the user first.
6. **Alert on it.** Use the `futureagi-monitoring` skill, or https://docs.futureagi.com/docs/observe/guides/setup-alerts. The rule is `evaluation_metrics` with `metric` set to the eval **config** ID, not the template ID. For a pass/fail eval, watch the **failed** share, a number from 0 to 1 (evals with choices also need `threshold_metric_value: "Failed"`). "Over 5% fail" is `threshold_type: static`, `greater_than`, `0.05`. The rule counts as done when a test message has arrived.
7. **Verify, then report.** After traffic flows, check the task with `get_eval_task` and confirm scores are arriving on new spans. Report the task, config, sampling rate and alert, with links.

`pause_eval_task` and `resume_eval_task` control a running task. Pause it before changing its config, so you don't mix two definitions in one series.

## Inline evals while tracing

traceAI eval tags (`register(eval_tags=...)`) configure **server-side** evals on exported spans, and only for EXPERIMENT projects. `register()` rejects them for OBSERVE projects, and they never score inside the app process: https://docs.futureagi.com/docs/sdk/tracing/eval-tags.

- For synchronous in-process scoring, call `fi.evals.evaluate()` yourself.
- For production (Observe) traffic, use eval tasks. They keep the app path fast, and you can change them without a deploy.

## Pitfalls

| Pitfall | Avoid it by |
| --- | --- |
| Scoring every span type | Filter by `observation_type` and span name |
| Mapping the root span when content lives on a child | Check 2 or 3 spans before creating the config |
| `sampling_rate: 0.1` meaning 10% | Pass `10`, because the field is a percentage |
| Changing a template while the task is running | Pause, make the change, then backfill so the series stays comparable |
| Treating an uncalibrated judge's trend as real | Calibrate first: [judge-calibration.md](judge-calibration.md) |
