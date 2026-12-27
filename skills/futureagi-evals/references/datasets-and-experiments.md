---
name: futureagi-datasets-and-experiments
description: Build an eval dataset (from traces, files, or synthetic generation), attach and run evals on it, and compare prompt/model variants as experiments.
---

# Datasets and experiments

## Build the dataset from reality

- **Source.** Production traces come first: they're the population the app actually serves. Add hand-written edge cases and synthetic rows only to cover gaps that traces don't (rare intents, adversarial inputs, new features). Label each row with its `source` so the slices stay honest.
- **Size.** 30 to 50 rows is enough to smoke-test a metric. Use 100 to 300 per slice to compare variants reliably. Detecting a 5-point difference needs a few hundred paired rows. Say so instead of over-claiming from 20.
- **Columns.** Include the input, the context the app had (retrieved chunks, tool results), the expected output when one exists, and the slicing fields (intent, customer tier, language, scenario). A slice that isn't a column can't be reported later.
- **Freeze it.** Experiments compare rows by ID. Don't edit rows between the runs you compare; make a new dataset or version instead.

## Create and fill (MCP)

1. `create_dataset` makes an empty dataset.
2. `create_dataset_column` for each input column. Every column must exist before rows are added.
3. `add_dataset_rows` with `cells: [{column_name, value}]`.
4. To pull rows from traces, run `search_traces` and then `get_trace` for the content, map the fields to columns, and show the user the mapping before you write anything.

Other paths:

- SDK: `fi.datasets` from the `futureagi` package uploads CSV, JSON, JSONL and XLSX and imports from Hugging Face. Remember the environment rule: don't install it next to `agent-learning-kit`.
- Synthetic generation: https://docs.futureagi.com/docs/dataset/concepts/synthetic-data
- Limits and data types: https://docs.futureagi.com/docs/dataset/reference/limits-and-data-types

## Attach and run evals on a dataset (MCP)

1. `list_eval_templates`, then `get_eval_template`, to find the template and its required inputs.
2. `configure_dataset_evaluation` with `template_id`, a lowercase `name` (letters, digits, `-` or `_`), and `config.mapping` (template input to dataset column). Use `run: false` to set it up without running.
3. `list_dataset_evaluations` with `eval_type: "user"` returns the **attached** eval IDs. Those, not template IDs, are what you pass to step 4.
4. `run_dataset_evals` with `user_eval_ids` (this costs credits, so get approval).
   - `failed_only: true` applies only to experiment evaluations (with `experiment_id`). There it retries **errored** cells, not rows that scored badly.
   - On a plain dataset, the flag is ignored and every row is re-run for the selected evals.
5. Read the results with `get_dataset`, or in the UI.

To generate outputs first (running the app's prompt over every row), use `add_dataset_prompt`, which creates a prompt output column and starts processing (this costs credits), then `get_dataset` to check cell status and completion. `get_dataset_prompt_stats` gives token, cost and timing statistics, not progress. Docs: https://docs.futureagi.com/docs/dataset/guides/run-a-prompt-on-every-row

## Experiments: compare variants on the same rows

An experiment runs each configuration (prompt version or agent version, × model and parameters) over one dataset, scores them all with the same evals, and can pick a winner that weighs evals against latency and tokens.

- MCP `create_experiment` **creates and starts** the run. It takes `name`, `dataset_id`, `prompt_config[]` (each entry has `prompt_id`/`prompt_version` or `agent_id`/`agent_version`, plus `model` and `model_params`), and `user_eval_metrics[]` (each `{template_id, name, config}`). The ID comes back as text inside `result`. Follow it with `get_experiment`.
- `experiment_type` can be `llm` (the default), `tts`, `stt` or `image`.
- Docs: https://docs.futureagi.com/docs/dataset/guides/run-an-experiment and https://docs.futureagi.com/docs/cookbook/quickstart/experimentation-compare-prompts

## Experiment design rules

- **Change one thing per arm.** If the prompt and the model both change, you can't attribute the difference to either. Run them as separate arms.
- **Include the baseline arm** (the current production configuration) in the same experiment, on the same dataset.
- **Name the arms after the variable**, such as `prompt-v7_gpt-4o-mini` and `prompt-v8_gpt-4o-mini`, so they sort into readable groups.
- **Compare row by row.** Count wins, losses and ties per row, and read the rows that flipped from pass to fail. A higher mean that hides new failures on a critical slice is a regression.
- **Repeat if it's close.** LLM outputs vary. If the margin is within run-to-run noise (re-run the baseline to measure that), report it as inconclusive.
- **Keep every arm**, including the losers. The number of things tried is part of the result.

## Offline in code (no platform writes)

For a quick local loop or CI, iterate rows and call `evaluate()` from `fi.evals` yourself. Write the results to JSON, and summarize pass rates by slice with completed and errored counts. This is enough for many CI gates. See [ci-gates.md](ci-gates.md).
