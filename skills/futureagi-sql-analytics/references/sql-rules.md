---
name: futureagi-sql-analytics-rules
description: What Future AGI SQL accepts - the columns of each dataset, refused functions and what to write instead, error messages and their fix, limits, and running SQL over REST.
---

# SQL rules

The dialect is ClickHouse, one `SELECT` or `UNION` per call. This page replaces a first call to `get_sql_catalog`, which is long. Call that tool if a column here is refused, or for `derived_metrics`.

## Columns

| Dataset | One row is | Columns you need | Windowed by |
| --- | --- | --- | --- |
| `spans` | one step | `id`, `trace_id` (String), `session_id`, `user_id` (UUID or null), `name`, `start_time`, `end_time`, `latency_ms`, `status`, `model`, `provider`, `total_tokens`, `cost` (US dollars), `attrs_string`, `attrs_number` | `start_time` |
| `traces` | one trace | `id` (UUID), `session_id`, `name`, `external_id`, `created_at`, `metadata` (JSON text) | `created_at` |
| `sessions` | one conversation | `id`, `external_id` (your session id), `first_seen` (when the last batch was stored), `locale` | `first_seen` |
| `users` | one end user | `id`, `external_id` (your user id), `user_id_type`, `first_seen`, `metadata` | `first_seen` |
| `eval_results` | one score | `config_id`, `eval_task_id`, `target_type` (`span`, `trace`, `session`), `span_id` (String), `trace_id` (UUID), `session_id`, `score`, `passed`, `label`, `error`, `created_at`, `config_deleted`, `inclusion_probability` | `created_at` |
| `annotations` | one human or auto label | `label_id`, `value` (JSON text), `notes`, `score_source`, `span_id`, `trace_id` (UUID), `session_id`, `created_at` | `created_at` |

- **Not there:** prompt and answer text, error messages, the parent span, input and output tokens as columns, environment, release, tags. Some are attributes: `attrs_number['gen_ai.usage.input_tokens']`, `attrs_number['gen_ai.usage.output_tokens']`, `attrs_string['gen_ai.prompt.template.version']`, `attrs_string['error.type']` if the app sets it. Names differ per instrumentor: find yours with `list_trace_properties`.
- **Attributes that SQL can't see:** true/false values, lists (such as `gen_ai.response.finish_reasons`; count cut-off answers with the JSON in the recipes), nested objects, and everything under `input.value`, `output.value`, `llm.prompt`, `llm.completion` and `retrieval.documents`. The key reads as empty, without an error. For an empty answer count `mapContains(attrs_number, 'gen_ai.usage.output_tokens') AND attrs_number['gen_ai.usage.output_tokens'] = 0`; for the rest filter in `list_spans`.
- Count requests with `uniqExact(trace_id)` on `spans`. Use `traces` only for its name, `external_id` or metadata.
- The span kind has no column. Its attribute depends on the SDK; step 2 of SKILL.md reads the common ones. It is best used to look, and `name` to select.
- `status` is `OK`, `ERROR` or `UNSET`. An error rate is `ERROR` ÷ all, never 1 minus `OK`.
- Some instrumentors copy messages and tool results into `attrs_string`. Don't select the whole map or those keys: the answer then holds customers' words and gets cut. Open the trace with `get_trace`.
- `metadata` set with traceAI is JSON text: `JSONExtractString(attrs_string['metadata'], 'region')`. On newer servers its numbers are also in `attrs_number['metadata.<key>']`.
- `config_id` to evaluator name: `list_dashboard_metrics` with `category: "eval_metric"`, `per_eval_config: true` and `project_ids` (one id as text, or several with commas). `name` is the `config_id`, `display_name` the evaluator.
- `config_deleted = 1` marks scores of a removed evaluator. The app hides them; add `WHERE config_deleted = 0` to match it.

## Refused, and what to write

| Refused | Write |
| --- | --- |
| `quantileIf(0.95)(ms, cond)` | `quantile(0.95)(if(cond, ms, NULL))` |
| `anyIf(x, cond)`, `argMinIf`, `argMaxIf` | `max(if(cond, x, NULL))`, `argMin(...)` in a CTE with a `WHERE` |
| `arrayJoin`, `ARRAY JOIN` | For the attribute keys: `GROUP BY toString(mapKeys(attrs_string))`, or `list_trace_properties` |
| `groupArray(x)` | `groupArray(20)(x)`, a size up to 1,000 |
| `toYYYYMM(t)` | `toStartOfMonth(t)` |
| `rand()`, `cityHash64(x)` | `ORDER BY substring(trace_id, 25)` for a random order |
| `ON toString(a.x) = b.y`, `ON a.x > b.y`, `CROSS JOIN`, a comma join | Cast in a CTE, join on plain columns, put the rest in `WHERE` |
| `WITH 5 AS x`, `EXISTS`, `ROLLUP`, named windows, `SETTINGS`, `FORMAT` | A literal, `IN (SELECT ...)`, `UNION ALL`, `OVER (...)`, nothing |

Accepted: CTEs, subqueries, `LEFT` and `FULL JOIN`, `USING`, window functions with `OVER (...)`, `LIMIT n BY col`, `HAVING`, `CASE`, `multiIf`, `countIf`, `sumIf`, `avgIf`, `uniqExactIf`, `argMin`, `argMax`, `ILIKE`, `match`, `corr`, `INTERVAL`, and time zones such as `toDate(start_time, 'Asia/Kolkata')`. `toStartOfWeek(d)` starts on Sunday, `toStartOfWeek(d, 1)` on Monday. An unmatched `LEFT JOIN` row has nulls. Don't use `WITH TOTALS`: ask for the total in its own query.

## Error messages

| Message | Cause and fix |
| --- | --- |
| "is both a column and the name given to a result"; on older servers "must be in GROUP BY or inside an aggregate" although it is | An alias has the name of a column: `round(sum(cost), 2) AS cost ... ORDER BY cost`. Call it `usd` |
| "incompatible types", or only "Query failed" on a join | String against UUID trace ids. Cast in a CTE |
| "ON requires equality between columns" | A function or a comparison inside `ON` |
| "at most 100 uniquely named output columns" | Two results without an alias, or too many columns. The same alias twice gives only "Query failed" |
| "is not available at that point in the query" | The column exists, but your CTE or subquery didn't select it |
| "Select a time window of at most 31 days" | Split the window. Counts and sums add up; distinct users and percentiles don't |
| `sql_slot_busy` (429) | A query of yours, or two of your organization, still run. Wait, or `cancel_sql` |
| "Configure the dedicated read-only SQL connection first" (503) | This self-hosted installation has no SQL set up. Use `query_dashboard_metrics` |
| "Project not available" (403) | An experiment project, or a project of another workspace |
| "exceeded the memory limit", "a row or byte limit", "30-second execution limit" | First leave out `attrs_string` where you can. Then take fewer days and add up; for distinct users and percentiles that is not possible, so use `query_dashboard_metrics` |

## Limits

31 days per query. 30 seconds. 10 million rows or 1 GB read. 10,000 result rows (`truncated`) and 100 per page (`result.next_offset`). 100 columns. 16 datasets per query. 32 KiB of SQL. Results are kept for 24 hours. The same query within 60 seconds returns the old result (`reused: true`); send `reuse: false` for a fresh one. Over a limit the query fails; it never returns a part as if it were all.

## Without MCP

The same service over REST, with the `X-Api-Key` and `X-Secret-Key` headers on `https://api.futureagi.com`:

1. `POST /tracer/sql-query/run/` with `project_id`, `sql`, `start`, `end`. It answers 202 with an `id`.
2. `GET /tracer/sql-query/<id>/?project_id=<project_id>` until `state` is `succeeded` or `failed`. All rows come in one answer.

In the app, the editor is in the project under Observe, in the Query view.
