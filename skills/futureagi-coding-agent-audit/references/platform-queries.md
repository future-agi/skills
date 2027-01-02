---
name: futureagi-coding-agent-audit-queries
description: Tested run_sql queries for coding agent traces in Future AGI - did all spans arrive, which tools fail, blind retries in one prompt, heavy sessions, and one before and after comparison.
---

# SQL for coding agent traces

Call `run_sql` with `project_id`, `sql`, `start` and `end` (ISO 8601, at most 31 days apart). If the answer says `queued` or `running`, call `get_sql_result` with its `id` and the same `project_id`. Window longer than 31 days: run it twice and compare.

The queries were run through the platform's SQL compiler, on spans with the attributes that the published Claude Code exporter sends. `trace_id` is one prompt (not with `gemini -p`, where each model call is its own trace: use `session_id`). `session_id` is one conversation. For Gemini CLI, replace `fi.span.kind` with `gen_ai.span.kind`; its cached tokens are always 0.

If SQL is not set up on a self-hosted instance, use `query_dashboard_metrics` for tokens and errors by day, and `search_traces` with `get_trace` for single prompts.

## 1. Did everything arrive? Run this first

```sql
SELECT toDate(start_time) AS day, uniqExact(trace_id) AS prompts,
  countIf(attrs_string['fi.span.kind'] = 'LLM') AS model_calls,
  countIf(attrs_string['fi.span.kind'] = 'TOOL') AS tool_calls,
  countIf(attrs_string['fi.agent.outcome'] = 'incomplete') AS incomplete,
  countIf(attrs_string['fi.agent.gap'] != '') AS gaps
FROM spans GROUP BY day ORDER BY day
```

Prompts without model calls: the platform refused the detail spans, or another exporter than ours filled the project. Look which with `SELECT name, count() AS n, sum(total_tokens) AS tokens FROM spans GROUP BY name ORDER BY n DESC LIMIT 20`:

- No spans with tokens: the detail is missing. Stop and fix that: every other number is wrong.
- Spans with tokens but without `fi.span.kind`: another exporter. In all queries here, count model calls with `total_tokens > 0` and tool calls with `attrs_string['tool.name'] != ''`.

## 2. Which tools fail or are slow

```sql
SELECT name, count() AS calls, uniqExact(session_id) AS sessions,
  countIf(status = 'ERROR') AS failed, round(100 * countIf(status = 'ERROR') / count(), 1) AS failed_pct,
  quantile(0.5)(latency_ms) AS p50_ms, quantile(0.95)(latency_ms) AS p95_ms, round(sum(latency_ms) / 60000, 1) AS total_min
FROM spans WHERE attrs_string['fi.span.kind'] = 'TOOL'
GROUP BY name ORDER BY failed DESC LIMIT 30
```

A shell tool is one row here, without the command. The local script splits it by program.

## 3. The same tool fails three or more times in one prompt

```sql
SELECT name, count() AS prompts, sum(n) AS failed_calls, max(n) AS worst
FROM (SELECT trace_id, name, count() AS n FROM spans
  WHERE attrs_string['fi.span.kind'] = 'TOOL' AND status = 'ERROR'
  GROUP BY trace_id, name HAVING count() >= 3) AS repeated
GROUP BY name ORDER BY failed_calls DESC LIMIT 20
```

To read a case, select its `trace_id` in the inner query and open it with `get_trace`. With content off you see the order of the steps, not their text.

## 4. Heavy sessions

```sql
SELECT session_id, uniqExact(trace_id) AS prompts, count() AS model_calls,
  round(sum(attrs_number['gen_ai.usage.input_tokens'] - 0.9 * attrs_number['gen_ai.usage.cache_read_tokens']
    + 0.25 * attrs_number['gen_ai.usage.cache_write_tokens'] + 5 * attrs_number['gen_ai.usage.output_tokens'])) AS weighted_tokens,
  argMin(attrs_number['gen_ai.usage.input_tokens'], start_time) AS start_context,
  max(attrs_number['gen_ai.usage.input_tokens']) AS peak_context,
  sum(attrs_number['gen_ai.usage.cache_read_tokens']) AS cache_read,
  sum(attrs_number['gen_ai.usage.cache_write_tokens']) AS cache_write,
  sum(attrs_number['gen_ai.usage.output_tokens']) AS output
FROM spans WHERE attrs_string['fi.span.kind'] = 'LLM'
GROUP BY session_id ORDER BY weighted_tokens DESC LIMIT 20
```

`input_tokens` already contains the cached tokens, so never add them. `weighted_tokens` counts in input tokens: cache read 0.1, cache write 1.25, output 5. Newer models read the cache for less: put 0.95 for 0.9 with Claude Opus and Sonnet 5.5 and 5.6 and most GPT-6 models, 0.975 with Claude Fable 5.1 and 5.2. Do not use the `cost` column to rank: it prices cached tokens at the full input rate, and coding agents read most of their input from the cache.

## 5. Before and after a change

Put the time of the change (UTC) in the last `SELECT`.

```sql
WITH per_prompt AS (
  SELECT trace_id, any(session_id) AS session, min(start_time) AS started,
    sum(attrs_number['gen_ai.usage.input_tokens']) AS input,
    sum(attrs_number['gen_ai.usage.cache_read_tokens']) AS cache_read,
    sum(attrs_number['gen_ai.usage.cache_write_tokens']) AS cache_write,
    sum(attrs_number['gen_ai.usage.output_tokens']) AS output,
    countIf(attrs_string['fi.span.kind'] = 'TOOL') AS tools,
    countIf(attrs_string['fi.span.kind'] = 'TOOL' AND status = 'ERROR') AS failed
  FROM spans GROUP BY trace_id)
SELECT if(started < toDateTime('2026-12-20 00:00:00'), 'before', 'after') AS side,
  count() AS prompts, uniqExact(session) AS sessions,
  round(median(input - 0.9 * cache_read + 0.25 * cache_write + 5 * output)) AS weighted_tokens_per_prompt,
  median(tools) AS tools_per_prompt, round(100 * sum(failed) / greatest(sum(tools), 1), 1) AS failed_tools_per_100
FROM per_prompt WHERE input > 0 GROUP BY side
```

For one tool, add its name to the two `countIf` conditions. Sessions that were open during the change count on both sides here; the local script leaves them out. Check the model mix on each side too (`GROUP BY model`).
