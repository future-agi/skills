---
name: futureagi-monitoring-baseline-queries
description: SQL for run_sql that shows which spans exist, takes the baseline of an alert metric, replays a threshold over past weeks, measures eval delay and failed share, and counts rows per day for sampling cost, plus the way without SQL.
---

# Baseline and replay

Run these with `run_sql` (`project_id`, `sql`, `start`, `end`; at most 31 days for each query), one at a time: a second query while one runs is refused with 429. If the state isn't `succeeded` yet, call `get_sql_result`. Names in `<...>` are yours to fill in.

## 1. Which rows are there?

```sql
SELECT name, upper(coalesce(nullIf(attrs_string['fi.span.kind'], ''), nullIf(attrs_string['gen_ai.span.kind'], ''),
         nullIf(attrs_string['traceloop.span.kind'], ''), nullIf(attrs_string['llm.request.type'], ''),
         nullIf(attrs_string['openinference.span.kind'], ''), attrs_string['gen_ai.operation.name'])) AS kind,
       model, count() AS spans,
       countIf(status = 'ERROR') AS errors, round(avg(latency_ms)) AS mean_ms,
       quantile(0.95)(latency_ms) AS p95_ms, round(sum(cost), 4) AS usd
FROM spans GROUP BY name, kind, model ORDER BY spans DESC LIMIT 30
```

The request span is usually the one with kind `AGENT` or `CHAIN` and as many rows as there are requests. A rule counts `LLM`, `CHAT`, `COMPLETION`, `TEXT_COMPLETION` and `GENERATE_CONTENT` as LLM spans, and `TOOL` and `EXECUTE_TOOL` as tool spans. Spans with an empty `kind` are in neither rate. If that span shows the same `usd` as the calls under it, the cost is stored twice and a cost rule adds both. If `mean_ms` and `p95_ms` are far apart, a rule on the mean misses slow requests: set a lower limit, and put p95 on the dashboard.

## 2. Baseline and replay of one rule

Fill in three things so that they match the rule: the rows (all names of that kind from query 1, or only those in the rule's filter), the value, and the window. `> 0.05` stands twice: it's the limit you test. `INTERVAL 0 HOUR` also stands twice: it moves the start of the windows.

```sql
WITH w AS (
  SELECT toStartOfInterval(start_time + INTERVAL 0 HOUR, INTERVAL 1 HOUR) - INTERVAL 0 HOUR AS win,
         count() AS n, countIf(status = 'ERROR') / count() AS v
  FROM spans WHERE name IN ('<tool span>', '<other tool span>')
  GROUP BY win
), b AS (
  SELECT win, n, v, v > 0.05 AS hit, lag(v > 0.05) OVER (ORDER BY win) AS was_hit FROM w
)
SELECT count() AS windows, quantile(0.5)(n) AS typical_rows, round(quantile(0.5)(v), 4) AS p50,
       round(quantile(0.95)(v), 4) AS p95, round(max(v), 4) AS worst,
       countIf(hit) AS alerts, countIf(hit AND NOT coalesce(was_hit, false)) AS incidents
FROM b
```

| Rule | Rows (`WHERE`) | Value |
| --- | --- | --- |
| `llm_api_failure_rates` | the names of the LLM spans | as printed |
| `error_rates_for_function_calling` | the names of the tool spans | as printed |
| `count_of_errors` | `name = '<request span>'` | `countIf(status = 'ERROR')` |
| `span_response_time` | `name = '<request span>'` | `avg(latency_ms)` |
| `token_usage` | `total_tokens > 0` | `sum(total_tokens)` |
| `daily_cost`, `daily_tokens_spent` at `alert_frequency` 1440 | `cost > 0`, or `total_tokens > 0` | `sum(cost)`, or `sum(total_tokens)`, with `INTERVAL 1 DAY` |

Read it like this:

- `windows` is 0: the `WHERE` matches nothing. That is not a quiet rule. Go back to query 1.
- `typical_rows` under 20 for a rate: one failure decides the value. Take a longer window or a count.
- `alerts` is the number of messages; `incidents` is the number of separate events. Many alerts for few incidents means that the rule repeats: raise `alert_frequency`.
- To see which windows break the limit, end with `SELECT win, n, v FROM b WHERE hit ORDER BY win` and compare them with the incidents that the user remembers.
- **Run it again with the start moved by half the window** (`INTERVAL 3 HOUR` for a window of 6). The real check looks back from the minute the rule was created, not from the full hour. In our test project, a 6-hour window found the incident with 0 and missed it with 3. If an incident disappears, the window is too long.
- The first and last window are incomplete.

A `daily_` rule that is checked every hour looks back 24 hours each time. Replay that with a moving sum, with the rule's filter in the `WHERE` (for `observation_type: ["llm"]`, the names of the LLM spans). In our test project, a limit of $0.63 was passed on 1 calendar day, but the hourly check would have sent 29 messages:

```sql
WITH h AS (
  SELECT toStartOfInterval(start_time, INTERVAL 1 HOUR) AS hr, sum(cost) AS usd
  FROM spans WHERE cost > 0 GROUP BY hr
), d AS (
  SELECT hr, sum(usd) OVER (ORDER BY hr RANGE BETWEEN 82800 PRECEDING AND CURRENT ROW) AS v FROM h
)
SELECT round(quantile(0.5)(v), 4) AS p50, round(max(v), 4) AS worst, countIf(v > 0.63) AS alerts FROM d
```

## 3. Eval scores: failed share, count and delay

```sql
SELECT e.config_id AS config_id, count() AS scored, round(avg(e.score), 4) AS mean_score,
       round(1 - avg(e.passed), 4) AS failed_share,
       quantile(0.5)(dateDiff('second', s.start_time, e.created_at)) AS p50_delay_s,
       quantile(0.95)(dateDiff('second', s.start_time, e.created_at)) AS p95_delay_s
FROM eval_results AS e INNER JOIN spans AS s ON e.span_id = s.id
WHERE e.error = 0 GROUP BY e.config_id
```

A delay of days means that a `historical` task scored old spans: add `AND e.eval_task_id = '<continuous task ID>'`, or start the window after that backfill. For a replay, put this in place of `w` in query 2, with `avg(e.score)` as the value if the eval gives a score:

```sql
WITH w AS (
  SELECT toStartOfInterval(s.start_time, INTERVAL 1 DAY) AS win, count(e.passed) AS n, 1 - avg(e.passed) AS v
  FROM eval_results AS e INNER JOIN spans AS s ON e.span_id = s.id
  WHERE e.error = 0 AND e.config_id = '<config ID>' GROUP BY win
)
SELECT win, n, round(v, 4) AS failed_share FROM w ORDER BY win
```

## 4. Rows per day, for the cost of sampling

```sql
SELECT toDate(start_time) AS day, count() AS rows
FROM spans WHERE name = '<span to score>' GROUP BY day ORDER BY day
```

Example: 20,000 rows a day, 2 evals, 10% sampling give 4,000 scores a day. At $1 per 1,000 scores that is $4 a day, about $120 a month. Each eval gets 2,000 scores a day, so a daily pass rate of 95% moves by about ±1 point by chance.

## Without SQL

`get_sql_catalog` shows `query_execution_available: false` when the server has no SQL. Then use `query_dashboard_metrics` with `granularity: hour`, a filter on `span_kind`, and `error_rate` next to `span_count`, and count the hours over the limit yourself. Three differences from the rule: `error_rate` is in percent (divide by 100), `latency` counts only root spans, and hours without rows come back as `null`.
