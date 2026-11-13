---
name: futureagi-online-evals
description: Score production traces with eval tasks (continuous or historical backfill), wire alerts, and check the task is scoring the right spans.
---

# Online evals on traces

Online evals attach an eval to traced production traffic. They need traces in a Future AGI project first; if there aren't any, set up tracing (the `futureagi-tracing` skill). Docs: https://docs.futureagi.com/docs/observe/guides/setup-evals

## Objects

- **Eval template**: the evaluator definition, either built-in or custom.
- **Eval config**: a template bound to a project, with a `mapping` from template inputs to span fields. List them with `list_eval_configs`; create one with `create_eval_config`.
- **Eval task**: which rows to score (`row_type` of `spans`, `traces`, `sessions` or `voiceCalls`, plus `filters`), how many (`sampling_rate` as a percentage from 1 to 100, and `spans_limit`), and when (`run_type`: `historical` for a one-off backfill over a time window, `continuous` for new traffic).

## Workflow

1. **Pick the target rows.** `search_traces` and `list_spans` show you the real span names and `observation_type` values (`llm`, `tool`, `chain`, `retriever`, `agent`, ...). Choose the narrowest set that contains the behavior. For example, score only the `llm` spans of the `answer` step, not every span. Scoring the wrong spans is the most common silent failure.
2. **Check the mapping.** List the fields the project can map for the task's row type: `GET /tracer/observation-span/get_eval_attributes_list/` with `filters={"project_id":"<id>"}` and `row_type` (`spans`, `traces` or `sessions`), using the key headers. Map each template input to one field from that list: a single value such as `output` or `spans.1.output.value`, not a group such as `spans.1.retrieval.documents`. If the content is spread over several fields, record one combined field at tracing time (the `futureagi-tracing` skill). Then open 2 or 3 matching spans with `get_trace` and confirm that the fields you'll map (input, output, context) actually hold the content. With OpenTelemetry instrumentation, the root span is often empty and the content sits on a child `llm` span.
3. **Create the config.** Call `create_eval_config` with `eval_template` (template UUID), `project` (project UUID) and `mapping`. Name it after what it measures.
4. **Backfill before going live.** Create a `historical` task over a recent window with a small `spans_limit` (100 to 500). Read the scores and reasons and spot-check them against the spans. This is your calibration pass. Ask the user before running it, because it costs credits.
5. **Go continuous.** Create the `continuous` task with a `sampling_rate` sized to the cost. 5 to 20% is usually enough to see a trend, and safety or PII checks may justify 100%. Confirm the expected daily volume and cost with the user first.
6. **Alert on it.** Connect an alert to the eval metric: https://docs.futureagi.com/docs/observe/guides/setup-alerts. List existing rules with `list_alert_rules`, and see what fired with `list_fired_alerts`.
7. **Verify, then report.** After traffic flows, check the task with `get_eval_task` and confirm scores are arriving on new spans. Report the task, config, sampling rate and alert, with links.

`pause_eval_task` and `resume_eval_task` control a running task. Pause it before changing its config, so you don't mix two definitions in one series.

## Inline evals while tracing

To score specific calls as they happen (synchronously, in the app process), traceAI supports eval tags on spans: https://docs.futureagi.com/docs/sdk/tracing/eval-tags. Prefer eval tasks for production traffic: they keep the app path fast, and you can change them without a deploy.

## Pitfalls

| Pitfall | Avoid it by |
| --- | --- |
| Scoring every span type | Filter by `observation_type` and span name |
| Mapping the root span when content lives on a child | Check 2 or 3 spans before creating the config |
| Mapping a group of fields (all documents, all turns) | Map one value from the attributes list; add a combined field at tracing time if needed |
| `sampling_rate: 0.1` meaning 10% | Pass `10`, because the field is a percentage |
| Changing a template while the task is running | Pause, make the change, then backfill so the series stays comparable |
| Treating an uncalibrated judge's trend as real | Calibrate first: [judge-calibration.md](judge-calibration.md) |
