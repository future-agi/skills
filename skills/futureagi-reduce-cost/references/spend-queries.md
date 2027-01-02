---
name: futureagi-reduce-cost-spend-queries
description: Tested SQL and metric queries for LLM spend and speed - calls counted twice, missing prices, prompt-cache share per day, spend by model, step, user, trace and session, loops, retries, money spent on failed requests, slow steps, cut-off answers, and apps with gateway traffic only.
---

# Spend queries

Run these with `run_sql`: `project_id` (an observe project), `sql`, `start` and `end` (ISO 8601, at most 31 days apart). If the answer has `state` `queued` or `running`, call `get_sql_result` with the same `project_id` and the job `id`. For a longer period, run one query per month and add up.

- **Failed model calls have no tokens and no cost**, and neither have streamed OpenAI calls without `include_usage`. `total_tokens > 0` leaves both out; only query 6 counts them. `model != ''` is no substitute: agent spans often carry a model name too.
- There is no column for the prompt or the parent span, and only the total token count is a column. Other counts sit in the `attrs_number` map, under names that differ by instrumentor. A missing key reads as 0.
- Send one query at a time: a second one is refused with `sql_slot_busy`. `arrayJoin`, `anyIf` and `groupArray` without a size are refused too; write `groupArray(10)(name)`. Don't name a result like a column of the inner query (`sum(usd) AS usd`). On "exceeded the memory limit", send it again, then take a shorter window; add up counts and sums over the windows, never percentiles or averages.
- `run_sql` says SQL isn't configured (some self-hosted installs)? Use query 3 and `list_sessions`; the rest needs SQL. No traces at all, only gateway traffic? Section 7.

## 1. Is every call counted once?

Run both before anything else. First, an agent span that repeats the tokens of the calls below it:

```sql
WITH s AS (
  SELECT trace_id, name, cost, total_tokens, sum(total_tokens) OVER (PARTITION BY trace_id) AS trace_tokens, count() OVER (PARTITION BY trace_id) AS spans_there,
    match(lower(concat(attrs_string['fi.span.kind'], ' ', attrs_string['gen_ai.span.kind'], ' ', attrs_string['openinference.span.kind'], ' ', attrs_string['gen_ai.operation.name'])), 'agent|chain') AS is_parent
  FROM spans WHERE total_tokens > 0),
p AS (SELECT *, sum(if(is_parent, 0, total_tokens)) OVER (PARTITION BY trace_id) AS call_tokens FROM s)
SELECT name, uniqExact(trace_id) AS traces,
  round(sum(cost), 4) AS extra_usd, any(trace_id) AS example_trace
FROM p WHERE (is_parent AND call_tokens > 0) OR (spans_there > 2 AND trace_tokens = 2 * total_tokens)
GROUP BY name ORDER BY extra_usd DESC LIMIT 10
```

Known cases: `pydantic_ai.agent.run` (traceAI for Pydantic AI 0.2.0) and `invoke_agent` spans of some OpenTelemetry agents. `get_trace` leaves the repeat of these two out of its total; SQL and the daily cost alert add it. An agent span whose own model calls aren't traced is no repeat, so look at one example in `get_trace` first.

Second, the same tokens twice in one trace:

```sql
WITH g AS (
  SELECT trace_id, total_tokens, count() AS calls, uniqExact(name) AS names, sum(cost) AS usd, concat(min(name), ' / ', max(name)) AS span_names
  FROM spans WHERE total_tokens > 0 AND name != '<extra span>' GROUP BY trace_id, total_tokens HAVING calls > 1)
SELECT span_names, if(names > 1, 'counted twice', 'repeated call') AS suspect, count() AS traces,
  round(sum(usd * if(names > 1, (names - 1) / names, (calls - 1) / calls)), 4) AS extra_usd, any(trace_id) AS example_trace
FROM g GROUP BY span_names, suspect ORDER BY extra_usd DESC LIMIT 20
```

- `counted twice`: two instrumentors record one call, for example LangChain's `ChatOpenAI` and OpenAI's `ChatCompletion`. The provider billed it once. The two spans can carry different model names (`gpt-4.1` and `gpt-4.1-2025-04-14`), so query 2 shows two models.
- `repeated call`: the app sent the same thing again. Open the example to confirm; short prompts can have equal counts by chance.

Found a double? Write its name in place of `<extra span>` in **every** query, here and in the before/after queries. As printed, the condition changes nothing. Don't move it from `sumIf` to `WHERE`: there the query still needs the span for the status, the time or the session.

## 2. Spend by model, with the holes in the data

```sql
WITH c AS (
  SELECT model, trace_id, cost, attrs_string['fi.cost.kind'] AS kind,
    greatest(attrs_number['gen_ai.usage.input_tokens'], attrs_number['llm.token_count.prompt']) AS tokens_in,
    greatest(attrs_number['gen_ai.usage.output_tokens'], attrs_number['llm.token_count.completion']) AS tokens_out,
    greatest(attrs_number['gen_ai.usage.output_tokens.reasoning'], attrs_number['gen_ai.usage.reasoning.output_tokens'], attrs_number['llm.token_count.completion_details.reasoning']) AS reasoning,
    greatest(attrs_number['gen_ai.usage.input_tokens.cache_read'], attrs_number['gen_ai.usage.cache_read_tokens'], attrs_number['gen_ai.usage.cache_read.input_tokens'], attrs_number['llm.token_count.prompt_details.cache_read']) AS cached,
    (mapContains(attrs_number, 'gen_ai.usage.input_tokens.cache_read') OR mapContains(attrs_number, 'gen_ai.usage.cache_read_tokens') OR mapContains(attrs_number, 'gen_ai.usage.cache_read.input_tokens') OR mapContains(attrs_number, 'llm.token_count.prompt_details.cache_read')) AS cache_known
  FROM spans WHERE total_tokens > 0 AND name != '<extra span>')
SELECT model, count() AS calls, uniqExact(trace_id) AS traces, round(sum(cost), 2) AS usd,
  sum(tokens_in) AS input_tokens, sum(tokens_out) AS output_tokens, countIf(cost = 0) AS calls_at_zero, countIf(kind = 'provider_reported') AS calls_with_own_cost,
  round(sumIf(cached, cache_known) / nullIf(sumIf(tokens_in, cache_known), 0), 3) AS cached_input_share,
  round(sum(reasoning) / nullIf(sum(tokens_out), 0), 3) AS reasoning_output_share
FROM c GROUP BY model ORDER BY usd DESC LIMIT 20
```

- `cached_input_share` **null**: nobody recorded cached tokens (traceAI-langchain doesn't, up to 0.2.5), so it says nothing about caching. **0**: they were recorded and nothing was cached.
- `calls_at_zero`: usually a model without a price. If only the calls with cached tokens are zero, a custom price doesn't help: for a few senders (Anthropic's own C# telemetry, for example) the platform doesn't price those calls.
- `calls_with_own_cost`: the app or the provider sent the cost with the span (`gen_ai.cost.total`). It wins over the price table.
- **Check the price:** input tokens × input price + output tokens × output price should be close to `usd`. Several times off means a wrong custom price or an old price table, and then the ranking by dollars is wrong too. With the small model's prices, the same sum answers "what would this have cost on the small model?" Call that the best case: it assumes the same answer length and the same number of calls.
- **Is caching still working?** Add `toDate(start_time) AS day` to the `WITH` part, `day` to the `SELECT` and the `GROUP BY`, and end with `ORDER BY day, model LIMIT 100`. A share that drops on one day points to a prompt change on that day.

## 3. Longer than 31 days, or no SQL

`query_dashboard_metrics` takes up to 12 months. It counts a repeated agent span twice, too, and you can't see that here:

```json
{"project_ids": ["<project_id>"], "time_range": {"preset": "30D"}, "granularity": "month",
 "metrics": [{"name": "cost", "type": "system_metric", "aggregation": "sum"},
             {"name": "input_tokens", "type": "system_metric", "aggregation": "sum"},
             {"name": "output_tokens", "type": "system_metric", "aggregation": "sum"}],
 "breakdowns": [{"name": "model", "type": "system_metric"}]}
```

## 4. Spend by step

```sql
SELECT name, attrs_string['gen_ai.prompt.template.name'] AS prompt, model, count() AS calls,
  round(count() / uniqExact(trace_id), 2) AS calls_per_trace, round(avg(total_tokens)) AS tokens_per_call,
  round(sum(cost), 2) AS usd
FROM spans WHERE total_tokens > 0 AND name != '<extra span>' GROUP BY name, prompt, model ORDER BY usd DESC LIMIT 30
```

Provider instrumentors give every call the same name (`ChatCompletion`, `Messages`), so the steps look like one. Then read the parent spans of three expensive traces with `get_trace`, and make the steps visible from now on: a span per step, or the prompt template name on the call (the `futureagi-tracing` skill).

## 5. The most expensive traces, conversations and users

```sql
SELECT trace_id, count() AS calls, sum(total_tokens) AS tokens, round(sum(cost), 4) AS usd,
  round(sum(cost) / sum(sum(cost)) OVER (), 4) AS share_of_spend
FROM spans WHERE total_tokens > 0 AND name != '<extra span>' GROUP BY trace_id ORDER BY usd DESC LIMIT 20
```

An even spread means that the prompt or the model is the cost, not single requests. Loops and retries, models and tools alike:

```sql
WITH g AS (SELECT trace_id, name, count() AS calls, sum(cost) AS step_usd FROM spans GROUP BY trace_id, name)
SELECT name, quantile(0.5)(calls) AS usual, max(calls) AS most, countIf(calls >= 5) AS traces_with_5_or_more,
  round(sumIf(step_usd, calls >= 5), 4) AS usd_there, argMax(trace_id, calls) AS example_trace
FROM g GROUP BY name HAVING most >= 5 ORDER BY usd_there DESC, most DESC LIMIT 20
```

`usd_there` is the cost of all calls of that step; only the calls above `usual` are waste. Write 2 in place of 5 to find single retries, but a step that normally runs twice shows up too. Retries inside an SDK never show (see the fixes). A looping tool costs $0 here: its price is in the model calls of the same trace. Read the request before you say "loop": one question about 14 orders really needs 14 lookups.

A trace is one turn of a chat, so turns that do no work show only per conversation:

```sql
WITH t AS (SELECT trace_id, any(session_id) AS sid, sumIf(cost, name != '<extra span>') AS trace_usd FROM spans GROUP BY trace_id)
SELECT sid, count() AS turns, round(sum(trace_usd), 4) AS usd
FROM t WHERE sid IS NOT NULL GROUP BY sid ORDER BY usd DESC LIMIT 10
```

Read two of them with `get_session`, or with `search_traces` and `session_id`. By user: the same query with `any(user_id)` in place of `any(session_id)`. Don't filter spans on `user_id`, as the example in `get_sql_catalog` does: the id is often only on the root span and the cost on the calls, so spend goes missing.

The same request in different traces, which is the most that a response cache could save (use one or two days):

```sql
WITH g AS (
  SELECT model, attrs_string['gen_ai.input.messages'] AS prompt, count() AS calls, sum(cost) AS usd FROM spans
  WHERE total_tokens > 0 AND name != '<extra span>' AND mapContains(attrs_string, 'gen_ai.input.messages') GROUP BY model, prompt)
SELECT model, sum(calls) AS all_calls, sum(calls) - count() AS repeats, round(sum(usd * (calls - 1) / calls), 4) AS repeat_usd
FROM g GROUP BY model ORDER BY repeat_usd DESC
```

No rows: the instrumentor doesn't send this attribute (traceAI does for OpenAI chat calls, but not for the Responses API, LangChain or Anthropic). Then read recent calls with `list_spans` and count equal inputs with equal `prompt_tokens`. Pass `filters` as this string: `[{"column_id":"node_type","filter_config":{"filter_type":"text","filter_op":"equals","filter_value":"llm","col_type":"SYSTEM_METRIC"}}]`.

## 6. Where the time goes, and what fails

```sql
SELECT name, model, count() AS calls, countIf(status = 'ERROR') AS failed, round(count() / uniqExact(trace_id), 2) AS per_trace,
  countIf(status != 'ERROR' AND model != '' AND total_tokens = 0) AS ok_without_tokens,
  round(quantile(0.5)(latency_ms)) AS p50_ms, round(quantile(0.95)(latency_ms)) AS p95_ms, round(sum(latency_ms) / 1000) AS total_s
FROM spans GROUP BY name, model ORDER BY total_s DESC LIMIT 30
```

A parent span contains the time of its children, so compare leaf spans (model, tool, retriever) with each other and never add up the rows. `ok_without_tokens` on a model span: the usage was not recorded, so its cost is missing, not zero.

The money that went into requests that failed in the end:

```sql
WITH t AS (
  SELECT trace_id, argMin(status, (start_time, -latency_ms)) = 'ERROR' AS failed, sumIf(cost, name != '<extra span>') AS trace_usd FROM spans GROUP BY trace_id)
SELECT count() AS traces, sum(failed) AS failed_traces, round(sumIf(trace_usd, failed), 4) AS usd_on_failed,
  round(sumIf(trace_usd, failed) / nullIf(sum(trace_usd), 0), 3) AS share_of_spend FROM t
```

It is a lower limit, because the failed call itself shows $0.

**Answers cut off by the token limit:** in the OpenAI Responses API they have status `ERROR`, with tokens and cost. For OpenAI chat and Anthropic, traceAI doesn't record the finish reason. Count the calls that used the whole limit, with `countIf(max_out > 0 AND tokens_out >= max_out)`, where `max_out` is `JSONExtractInt(attrs_string['gen_ai.request.parameters'], 'max_tokens')` (or `max_completion_tokens`) and `tokens_out` comes from query 2.

## 7. Only gateway traffic, no traces

- Totals: `get_gateway_analytics` with `start` and `end`; without them it covers the last 24 hours.
- By model, provider, key or user: `GET /agentcc/analytics/cost-breakdown/?group_by=model&start=...&end=...` (or `provider`, `api_key_id`, `user_id`). No MCP tool has it. Without REST access, ask the user to open the gateway's analytics page.
- The most expensive requests: `list_gateway_request_logs` with `started_after` and `ordering: "-cost"`. Conversations: `list_gateway_sessions`.
- Cached input tokens: only in the details of one request, `GET /agentcc/request-logs/<id>/` (`cached_tokens`). Compare about 20 requests from before the change with 20 from after it.
