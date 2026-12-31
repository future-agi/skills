---
name: futureagi-reduce-cost-before-after
description: Tested SQL that shows if a change really saved money and quality held - cost, calls, tokens, errors and time per trace and day, cost and turns per conversation, cost per good answer, and two variants live at the same time.
---

# Before and after a change

Run these with `run_sql`, as the spend queries. If query 1 there found a span that counts twice, write its name in place of `<extra span>`. In B and C, put in the time of your release.

## A. Per day

Per trace, because that is what the user waits for and what one answer costs:

```sql
WITH t AS (
  SELECT trace_id, min(start_time) AS started, sumIf(cost, name != '<extra span>') AS usd, sumIf(total_tokens, name != '<extra span>') AS tokens, countIf(total_tokens > 0 AND name != '<extra span>') AS calls,
    if(countIf(status = 'ERROR') > 0, 1, 0) AS failed, dateDiff('millisecond', min(start_time), max(end_time)) AS ms
  FROM spans GROUP BY trace_id)
SELECT toDate(started) AS day, count() AS traces, round(avg(usd), 5) AS usd_per_trace,
  round(sum(usd) / nullIf(countIf(failed = 0), 0), 5) AS usd_per_trace_without_error, round(avg(calls), 2) AS calls_per_trace,
  round(sum(tokens) / nullIf(sum(calls), 0)) AS tokens_per_call, round(avg(failed), 4) AS share_with_error, round(quantile(0.5)(ms)) AS p50_ms, round(quantile(0.95)(ms)) AS p95_ms
FROM t GROUP BY day ORDER BY day
```

## B. Per conversation

A drop in cost per trace is worth nothing if people have to ask again:

```sql
WITH t AS (SELECT trace_id, any(session_id) AS sid, min(start_time) AS started, sumIf(cost, name != '<extra span>') AS trace_usd FROM spans GROUP BY trace_id),
s AS (SELECT sid, min(started) AS first_turn, max(started) AS last_turn, count() AS turns, sum(trace_usd) AS session_usd FROM t WHERE sid IS NOT NULL GROUP BY sid)
SELECT multiIf(last_turn < toDateTime('2026-12-12 09:00:00', 'UTC'), 'before', first_turn >= toDateTime('2026-12-12 09:00:00', 'UTC'), 'after', 'both') AS period,
  count() AS sessions, round(avg(session_usd), 5) AS usd_per_session, round(avg(turns), 2) AS turns_per_session, max(turns) AS max_turns
FROM s GROUP BY period
```

Leave out `both` (conversations that ran across the release). Take the same number of days before and after it: a conversation that the edge of the window cuts off looks short and cheap.

## C. Per good answer

Needs an online eval that scores the traces (`config_id` from `list_eval_configs`). Without one, `usd_per_trace_without_error` in query A is a weaker substitute: it knows errors, not wrong answers.

```sql
WITH s AS (SELECT trace_id, min(start_time) AS started, sumIf(cost, name != '<extra span>') AS usd FROM spans GROUP BY trace_id),
e AS (SELECT toString(trace_id) AS trace_id, min(passed) AS good FROM eval_results
      WHERE config_id = toUUID('<config_id>') AND error = 0 AND passed IS NOT NULL GROUP BY trace_id)
SELECT if(s.started < toDateTime('2026-12-12 09:00:00', 'UTC'), 'before', 'after') AS period, count() AS scored_traces, round(avg(e.good), 3) AS pass_rate,
  round(avg(s.usd), 5) AS usd_per_trace, round(sum(s.usd) / nullIf(sum(e.good), 0), 5) AS usd_per_good_answer
FROM s INNER JOIN e ON s.trace_id = e.trace_id GROUP BY period
```

- **`start` and `end` select a score by when it was made, not by when the trace ran.** Scores added later (a backfill of the old traffic) are missing without an error if `end` is the end of the old window. So use one window from the first trace until now, and put the release time in the query.
- **Did prompt caching start or stop between the periods?** The recorded cost doesn't show it (see the fixes). Correct both periods first, or a real saving looks like a rise.
- An eval that gives a number has no `passed`. Use `if(min(score) >= 0.7, 1, 0) AS good` and `score IS NOT NULL`, with the threshold that the user agreed.
- Compare `scored_traces` with all traces of the period: a small or a differently sampled share is a different population.
- **Both variants live at the same time (a part release)?** Compare them in one window: put `max(if(name = '<step>', model, '')) AS variant` into the first `WITH` part of these queries and group by it instead of the day or the period. That is fair only if the traffic was split at random, by user or conversation and not by call.
