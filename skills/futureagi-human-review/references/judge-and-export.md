---
name: futureagi-human-review-judge-and-export
description: Compare an LLM judge or online eval with settled human labels (confusion counts, recall and precision on failures, kappa), improve its rubric without fooling yourself, and export the labels into a golden dataset.
---

# Check a judge, then export

## Compare on the same items

The queue export also holds the judge's results, so one file is enough:

- **Dataset rows**: attach the judge after the labels are in, with `configure_dataset_evaluation` (`run: false`). Look up its ID with `list_dataset_evaluations(eval_type="user")`, tell the user how many judge calls it costs, and after their yes `run_dataset_evals`. It scores **every** row again and replaces earlier results. When all cells are done and none failed, export the queue **again**: each row now has the judge's column.
- **Traces, spans and simulated calls** that an online eval already scored: the export has the results under `evals`. No new run, no cost. Dataset rows that were copied from traces do not have them: run the judge on the dataset.

```bash
python3 scripts/agreement.py round1.json split.json --label "Refund policy followed" --fail Failed \
  --skip "Cannot tell" --final expert@example.com --judge refund-judge
```

`--judge` is the name of the evaluation. For a judge that ran somewhere else, pass a file `verdicts.json` with `{source_id: verdict}`.

**The words must match.** A Pass/Fail evaluation says `Passed` and `Failed`. For a label with other words, translate: `--rename Passed=up --rename Failed=down`. First check that both answer **the same question**: "helpful" against "followed the policy" gives a number that means nothing. A numeric score needs a limit that the user agreed on before the result.

A trace with several results of one judge (one per span) counts as failed when one of them failed. Tell the user.

Two endpoints look like this job:

- `/model-hub/eval-templates/<id>/judge-agreement/`, the one in the docs, compares with **feedback on eval results**, not with queue labels.
- `/model-hub/eval-templates/<id>/agreement/?dataset_id=...&label_id=...`, on newer servers and not in the docs, does compare queue labels on dataset rows with the evaluation on the same dataset: matrix, kappa, precision and recall. It drops split rows into `excluded`, counts "Cannot tell" as a verdict, and gives no interval. Good for a second opinion on the script's numbers.

## Read the result

- Start with the failures that the judge missed, one by one. Then recall and precision on failures **with counts**: 9 of 10 caught means somewhere between 60% and 98%; 27 of 30 means 74% to 97%.
- Put the judge's kappa next to the kappa between the people. If people reach 0.65, do not ask 0.9 from the judge: fix the rule.
- If the set has more failures than production (it should), precision there is better than it will be in production. Say so, or report the random items alone.

| Use of the judge | Ask for |
| --- | --- |
| sorting items for people | recall on failures that saves work; precision matters little |
| trend on a dashboard | kappa of 0.6 or more, and the same judge version all the time |
| gate in CI, alert, block | the user's own limit for missed failures and false alarms, met on held-out items, at the lower end of the interval |

"Not ready" is a good answer. Say which number is missing and how many more labeled failures would decide it.

## Improve it

The script puts each item into a fixed part by its ID: two thirds `tune`, one third `holdout`.

1. Work with `--part tune` only. Sort each difference: the rubric lacks a rule the people use, the judge lacks input (a tool result, the policy text), or the person was wrong (that person corrects it).
2. Move the rules that came from the pilot and from `tune` items into the judge's instructions, word for word. Examples for the judge, also a ground-truth set, come from the same items: a judge that has seen the answer is not tested.
3. Change the text, not the pass threshold. Save it as a new version and run again. Each run costs credits.
4. Run `--part holdout` once and report that number. If you change something afterwards, you need new held-out items.

Look at "Failed by part" first. With 30 failures in the set, `holdout` has about 10. That can reject a bad judge, but not approve a gate: for a gate, collect 30 failures in `holdout` alone.

The `futureagi-evals` skill covers writing the evaluator, online evals and the CI gate.

## Export into a dataset

**Copy of the queue**: `client.annotation_queues.export_to_dataset(queue_id, dataset_name="refund-policy-labels-v1")`, or queue > Export > Export to Dataset ([guide](https://docs.futureagi.com/docs/annotations/guides/export-annotations), also for choosing columns). It writes a new dataset for the team: ask first.

- Only `completed` items go in, unless you pass `status_filter`. Compare `rows_created` with the completed count.
- Each reviewer gets their own columns: "<label> annotation 1 score", "... annotator email", "... notes", "... score source". Number 1 is whoever answered first **on that row**, not one person. **There is no column with the settled verdict.** Do not use "annotation 1" as the truth.
- The rows are copies. The labels stay with the original rows, so compare judges on the original dataset.

**Golden dataset**: build one clean table from `settled.json` (written by `--out`) and the input and output in the export: `input`, `output`, `human_verdict`, `verdict_basis`, `reason`, `source_id`, `rule_version`, `part`. Ask first. Over MCP: `create_dataset_with_columns`, or `create_dataset` and one `create_dataset_column` (type `text`) per column on older servers. Then `add_dataset_rows` with `rows: [{"cells": [{"column_name": "input", "value": "..."}]}]`.

- For "only what reviewers marked wrong", filter on the settled verdict and say how many split items you left out.
- `settled.json` holds the reviewers' emails, and items can hold customers' names. Neither belongs in the dataset unless the test needs it.
- Read the dataset back with `get_dataset`: row count, count per verdict, no empty verdict.
- Label at least a sample again when the policy, the product or the rule version changes.
