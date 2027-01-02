---
name: futureagi-sql-analytics-recipes
description: Tested SQL for two versions or periods with a noise check, tool failures and speed, slow requests and loops, conversations by length, new and active users, users by share of spend, eval pass rate with coverage, plus the JSON for answers cut off at the token limit and for checking a result with dashboard metrics.
---

# Recipes

Every query was run against data with known answers. Change the names and dates in quotes. For requests grouped by any attribute, use the query in step 3 of SKILL.md. If step 2 showed an agent row that repeats the usage of its calls, write `sumIf(cost, name != 'invoke_agent')` for every `sum(cost)` here, and the same for `total_tokens`.

## Two versions or two periods, with a noise check

```sql
WITH t AS (
  SELECT trace_id, any(session_id) AS sid, argMin(status, (start_time, -latency_ms)) = 'ERROR' AS failed,
    argMin(latency_ms, (start_time, -latency_ms)) AS ms, sum(cost) AS usd,
    multiIf(max(attrs_string['app.version']) = 'v1.8', 'old', max(attrs_string['app.version']) = 'v1.9', 'new', '') AS side
    -- by time instead: if(min(start_time) < toDateTime('2026-12-28 00:00:00', 'UTC'), 'old', 'new') AS side
  FROM spans GROUP BY trace_id
), a AS (
  SELECT countIf(side = 'old') AS n1, countIf(side = 'new') AS n2,
    countIf(side = 'old' AND failed) AS f1, countIf(side = 'new' AND failed) AS f2,
    uniqExactIf(sid, side = 'old' AND failed) AS failed_sessions_old, uniqExactIf(sid, side = 'new' AND failed) AS failed_sessions_new,
    quantile(0.5)(if(side = 'old', ms, NULL)) AS p50_old, quantile(0.5)(if(side = 'new', ms, NULL)) AS p50_new,
    quantile(0.95)(if(side = 'old', ms, NULL)) AS p95_old, quantile(0.95)(if(side = 'new', ms, NULL)) AS p95_new,
    quantile(0.5)(if(side = 'old', usd, NULL)) AS median_usd_old, quantile(0.5)(if(side = 'new', usd, NULL)) AS median_usd_new,
    sumIf(usd, side = 'old') / countIf(side = 'old') AS mean_usd_old, sumIf(usd, side = 'new') / countIf(side = 'new') AS mean_usd_new,
    maxIf(usd, side = 'new') / sumIf(usd, side = 'new') AS largest_new_share
  FROM t
)
SELECT *, round(100 * f1 / n1, 1) AS old_pct, round(100 * f2 / n2, 1) AS new_pct,
  round((f2 / n2 - f1 / n1) / sqrt((f1 + f2) / (n1 + n2) * (1 - (f1 + f2) / (n1 + n2)) * (1 / n1 + 1 / n2)), 2) AS z
FROM a
```

- `z` above 2 or below -2: chance alone gives that in about 1 case of 20, so call it a change. In between, say that it isn't shown. If you compared ten groups, there is a chance of more than a third that one passes 2 by luck: ask for 3.
- `z` needs at least 5 failures on each side. It also takes every failure as independent. If `f2` is much larger than `failed_sessions_new`, a few conversations failed again and again: compare failed conversations ÷ conversations.
- Then group by `side` and model (or plan, language) and compare the share of each group before you credit the release.

## Tools and steps: calls, failures, speed

```sql
SELECT name, count() AS calls, countIf(status = 'ERROR') AS failed, round(100 * countIf(status = 'ERROR') / count(), 1) AS failed_pct,
  uniqExactIf(trace_id, status = 'ERROR') AS requests_hit, round(count() / uniqExact(trace_id), 1) AS calls_per_request,
  quantile(0.5)(latency_ms) AS p50_ms, round(quantile(0.95)(latency_ms)) AS p95_ms, any(if(status = 'ERROR', trace_id, NULL)) AS example
FROM spans WHERE name IN ('lookup_order', 'issue_refund')  -- the tool names from step 2
GROUP BY name ORDER BY failed DESC LIMIT 20
```

Rank by `failed` for the most damage and by `failed_pct` for the least reliable tool, and say which one you used. A tool that catches its own error and returns it as text has status `OK`, so 0 failures is not proof: open two of its spans. Loops are requests with many calls: count them per `trace_id` with `HAVING count() > 5`.

## Which step makes the slow requests slow

Time per request, not per call: a loop of 14 short calls looks harmless in an average per call.

```sql
WITH t AS (
  SELECT trace_id, argMin(latency_ms, (start_time, -latency_ms)) AS ms FROM spans GROUP BY trace_id
), f AS (
  SELECT trace_id, ms >= (SELECT quantile(0.95)(ms) FROM t) AS slow FROM t
)
SELECT s.name AS step, uniqExactIf(s.trace_id, f.slow) AS slow_requests, countIf(f.slow) AS calls_in_slow,
  round(sumIf(s.latency_ms, f.slow) / uniqExactIf(s.trace_id, f.slow)) AS ms_when_slow,
  round(sumIf(s.latency_ms, NOT f.slow) / uniqExactIf(s.trace_id, NOT f.slow)) AS ms_otherwise
FROM spans AS s JOIN f ON s.trace_id = f.trace_id
GROUP BY s.name HAVING slow_requests > 0 ORDER BY slow_requests * ms_when_slow DESC LIMIT 20
```

The first row is the root span itself. The cause is a step whose `ms_when_slow` is far above `ms_otherwise`, or one with many more calls than requests. Parallel steps and nested spans overlap, so the times don't add up to the total.

## New and active users

```sql
WITH u AS (
  SELECT user_id, min(start_time) AS first_at, max(start_time) AS last_at FROM spans WHERE user_id IS NOT NULL GROUP BY user_id
)
SELECT countIf(last_at >= toDateTime('2026-12-22 00:00:00', 'UTC')) AS active,
  countIf(first_at >= toDateTime('2026-12-22 00:00:00', 'UTC')) AS new_users
FROM u
```

Start the window as early as you can (31 days at most). "New" then means "not seen in the days before". Say how many days those are, and if the project's data starts inside them, that everybody looks new. The same with `session_id` counts conversations.

## Users: ranking and share of the total

By request, because the user id is often only on the root span and the cost on the calls. Order by `tokens_n` for a ranking by tokens.

```sql
WITH t AS (
  SELECT trace_id, any(user_id) AS uid, max(attrs_string['user.id']) AS user_name, any(session_id) AS sid, sum(cost) AS usd, sum(total_tokens) AS tokens
  FROM spans GROUP BY trace_id
), u AS (
  SELECT uid, max(user_name) AS customer, count() AS requests, uniqExact(sid) AS conversations, sum(tokens) AS tokens_n, sum(usd) AS spend
  FROM t WHERE uid IS NOT NULL GROUP BY uid
)
SELECT customer, uid, requests, conversations, tokens_n, round(spend, 4) AS spend_usd,
  round(100 * spend / sum(spend) OVER (), 1) AS share_pct,
  round(100 * sum(spend) OVER (ORDER BY spend DESC, uid) / sum(spend) OVER (), 1) AS running_pct
FROM u ORDER BY spend DESC, uid LIMIT 10
```

Don't take the name from a join with `users`: people who wrote again after the window are missing there. The share leaves out spend without a user. For one customer by your own id, add `WHERE customer = 'acme-42'` to the last `SELECT` and leave out the two shares.

## Conversations: length, failures, cost

```sql
WITH t AS (
  SELECT trace_id, any(session_id) AS sid, argMin(status, (start_time, -latency_ms)) = 'ERROR' AS failed, sum(cost) AS usd
  FROM spans GROUP BY trace_id
), c AS (
  SELECT sid, count() AS turns, sum(failed) AS failed_turns, sum(usd) AS total_usd FROM t WHERE sid IS NOT NULL GROUP BY sid
)
SELECT multiIf(turns = 1, '1', turns <= 3, '2-3', turns <= 7, '4-7', '8+') AS length, count() AS conversations, sum(turns) AS requests,
  round(100 * sum(failed_turns) / sum(turns), 1) AS failed_pct, round(100 * countIf(failed_turns > 0) / count(), 1) AS hit_by_error_pct,
  round(quantile(0.5)(total_usd), 5) AS median_usd, round(avg(total_usd), 5) AS mean_usd
FROM c GROUP BY length ORDER BY min(turns)
```

Longer conversations have more chances to hit an error, so `hit_by_error_pct` rises with length by itself. Only `failed_pct` answers "do long conversations fail more?". For one figure over all conversations, select from `c` without the bucket. A conversation that began before the window looks shorter than it is. For "turn 1 against turn 15", number the requests in `t`: `row_number() OVER (PARTITION BY sid ORDER BY at) AS turn`, with `min(start_time) AS at`.

## Eval pass rate, by version and with coverage

First see what was scored:

```sql
SELECT config_id, target_type, count() AS scores, round(100 * avg(passed), 1) AS pass_pct, round(avg(score), 3) AS avg_score,
  countIf(error = 1) AS broken, min(created_at) AS first_score, max(created_at) AS last_score
FROM eval_results WHERE config_deleted = 0 GROUP BY config_id, target_type ORDER BY scores DESC
```

The name of a `config_id` is in `list_dashboard_metrics` (see `sql-rules.md`). `list_eval_tasks` shows in its filters which step the task scores. Then, for scores on spans:

```sql
WITH e AS (
  SELECT span_id, toString(trace_id) AS trace_key, argMax(passed, (created_at, id)) AS verdict
  FROM eval_results WHERE target_type = 'span' AND config_id = toUUID('<config_id>')
  GROUP BY span_id, trace_key
), v AS (
  SELECT trace_id, max(attrs_string['app.version']) AS version FROM spans GROUP BY trace_id
)
SELECT v.version AS version, count() AS eligible, countIf(e.span_id IS NOT NULL) AS judged,
  countIf(e.verdict = 0) AS failed, countIf(e.span_id IS NOT NULL AND e.verdict IS NULL) AS no_verdict,
  round(100 * avg(e.verdict), 1) AS pass_pct
FROM spans AS s JOIN v ON s.trace_id = v.trace_id LEFT JOIN e ON s.id = e.span_id AND s.trace_id = e.trace_key
WHERE s.name = 'decide_next_step'  -- the step that the eval task scores
GROUP BY v.version ORDER BY version
```

`argMax` keeps the latest verdict when a span was scored twice. If `judged` is far below `eligible` for one version, the two rates come from different traffic: say so, and don't rank them. For an evaluator with a number use `score` in place of `passed`, for one with categories group by `label`. Scores on a trace that an eval task wrote carry the root span's `span_id`, so tell them apart by `target_type` and join them by `trace_id`. Scores on a session have only `session_id`.

## Answers cut off at the token limit, per model

Look at one call with `get_span` first: the key and the word differ per provider (`max_tokens`), and if the value is text and not a list, use `filter_type` `text`. Then call `query_dashboard_metrics`, and a second time with `filter_op` `is_not_null` and no `filter_value` for the total:

```json
{"project_ids": ["<project_id>"], "granularity": "month",
 "time_range": {"custom_start": "2026-12-01T00:00:00Z", "custom_end": "2026-12-29T00:00:00Z"},
 "metrics": [{"name": "span_count", "type": "system_metric", "aggregation": "count_distinct"}],
 "breakdowns": [{"name": "model", "type": "system_metric"}],
 "filters": [{"column_id": "gen_ai.response.finish_reasons", "filter_config": {"filter_type": "array", "filter_op": "contains", "filter_value": ["length"], "col_type": "SPAN_ATTRIBUTE"}}]}
```

## The second check

Requests, failures and latency: the call in step 6 of SKILL.md. Read `aggregate_value` of each series, and trust it when `query_status` is `complete` and `query_sampled` is false. To split it, add `"breakdowns": [{"name": "app.version", "type": "custom_attribute"}]`, or `{"name": "model", "type": "system_metric"}`. That works only for a value that the root span carries. No group at all, or one without a name (often the model), means that it doesn't, and only SQL can make that split.

Cost and people, without the filter (for the one exception see step 6), are the metrics `cost` and `tokens` with `sum`, and `session_count` and `user_count` with `count_distinct`. The last two may differ from SQL if user or session identities were merged.

An eval pass rate is the metric `{"name": "<config_id>", "type": "eval_metric", "aggregation": "pass_rate", "property_id": "eval_config:<config_id>"}`. It is a fraction (0.75) and has no `aggregate_value`: use `granularity` `month`, keep the window inside one month, and read the only point. It counts differently from SQL. It keeps only the newest score per trace and time bucket, so an evaluator that scores three steps of a trace counts once. And it counts by evaluator, not by `config_id`: a second configuration of the same evaluator, and its runs on datasets in this workspace, are in the number too. If that applies, check the SQL by hand instead: open five scored traces, passed and failed, with `get_trace`.
