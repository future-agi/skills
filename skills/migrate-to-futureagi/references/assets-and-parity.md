---
name: futureagi-migrate-assets
description: Move datasets, prompts, evaluators and historical traces into Future AGI with scripts where no importer exists, then prove parity.
---

# Moving assets and proving parity

Where no importer exists, write a small, re-runnable script: export from the source, transform, load into Future AGI. Keep it in the repo (for example `scripts/migrate_<asset>.py`), make it idempotent (skip rows that already exist, keyed on the source ID), and dry-run it with a printed summary before writing anything.

## Datasets

1. Export each dataset from the source to JSONL, one row per line, keeping the source row ID.
2. Map columns: input, expected output, context or metadata, and the source ID. Keep the column names the team uses.
3. Load them:
   - the MCP path: `create_dataset`, then `create_dataset_column` for each column, then `add_dataset_rows` in batches
   - or the `futureagi` SDK (`fi.datasets`), which uploads JSONL and CSV directly. Run it in an environment without `agent-learning-kit`.
4. Verify row counts and spot-check 5 rows field by field.

Docs: https://docs.futureagi.com/docs/dataset/guides/create-a-dataset

## Prompts

There's no automated import from any platform. Use the `futureagi-prompts` skill's migration reference:

1. Export each prompt with every version you need (usually the current production version plus one or two before it).
2. Convert the variable syntax to `{{name}}` (Langfuse `{{x}}` is unchanged; Jinja and LangSmith f-string `{x}` need converting) and keep the message roles.
3. Create the template, commit the versions in order, and move the `Production` label to the version that's currently live on the source.
4. Diff the rendered output against the source prompt for representative variables. They must match.

## Evaluators

1. List the source evaluators that actually inform decisions, and drop the dead ones.
2. Map each to a Future AGI evaluator (the `futureagi-evals` skill's choose-an-evaluator reference): a local metric when it's deterministic, a Turing template when one already measures it, otherwise a custom template with the ported rubric.
3. **Recalibrate**: run the old and new evaluators on the same 50 or more labeled rows and report agreement between them and against the human labels. A different judge model shifts scores, so set new thresholds from data, not from the old platform.
4. Recreate the online scoring rules as eval tasks with the same sampling and filters.

## Historical traces

- **Langfuse**: use the platform import (backfill by date range), and let it sync until the SDK switch is done.
- **Everywhere else**: there's no import. Ask what the history is *for*:
  - "We look at old traces when debugging" → keep the old platform read-only until its retention runs out.
  - "We need them as test cases" → export the relevant ones as dataset rows (the dataset path above).
  - "We need trend continuity" → export the daily aggregates and record the cut-over date on dashboards.
- Replaying old traces as new OTLP spans is possible, but it loses fidelity and confuses timelines. Do it only if the user insists, mark the replayed spans with a `migrated: true` metadata field, and put them in a separate project.

## Parity checklist (same window, both platforms)

| Check | Pass when |
| --- | --- |
| Request and trace counts | Within about 1% (sampling and retries explain any difference) |
| Error rate | Same order of magnitude, with the same top error types |
| Token and cost totals | Within the pricing-table differences (note models with custom pricing) |
| Sessions and users | The same distinct counts |
| Eval scores on the migrated dataset | Within judge noise, after recalibration |
| Prompts | Render identically for the test variables |
| Alerts | A forced test condition fires in Future AGI |

Report the table with the numbers and get the user's sign-off before any decommissioning step.
