---
name: futureagi-sql-analytics
description: Get a number you can trust from production traces with Future AGI SQL (run_sql). Use for how many, how often, what share, which model, tool or customer is worst or costs most, p95 latency, failure rate, spend per user, trends, before and after a release.
---

# Numbers from production traces

The danger here is not the query that fails. It is the query that runs and is wrong. In our test data 10.6% of the requests of one project failed, and "error rate by model" over its spans returned 0.0% for every model. In a second project the total cost came out exactly double. So: pick the unit, look at the data, know the traps, and check the result with a second source.

**Another job?** Load that skill instead, if it is installed - why something fails, or why a cost or number jumped: `futureagi-investigate`; alerts and dashboards: `futureagi-monitoring`; making the app cheaper: `futureagi-reduce-cost`.

<!-- BEGIN shared/ground-rules.md (edit there, then run scripts/sync_shared.py) -->
## Ground rules

- **Installed code beats this skill, and this skill beats stale docs.** Before writing code against a Future AGI SDK, confirm the names against the installed package (import it, read `help()`), or fetch the current docs page. `references/platform.md` explains how.
- **Retired packages.** `ai-evaluation`, `agent-opt` and `agent-simulate` are retired. Install `agent-learning-kit` instead; it keeps the same `fi.evals`, `fi.opt` and `fi.simulate` imports. Many docs pages still show the old `pip install` lines, so translate them rather than copying them.
- **One `fi` distribution per environment.** `futureagi` (prompts, datasets, knowledge bases, annotation queues) and `agent-learning-kit` (evals, Protect, simulate, optimize) both install into the `fi` package. Up to `agent-learning-kit` 0.3.8 they overwrite each other's files, so one of them breaks; from 0.3.9 on they share none. Keep them in separate environments (for example the app and the eval/CI job), or use the MCP server or REST API for the other side.
- **Secrets stay out of the transcript.** Credentials are `FI_API_KEY` and `FI_SECRET_KEY`, and `FI_BASE_URL` is needed only for self-hosted instances. Check whether a key is set by name (`[ -n "$FI_API_KEY" ]`, or grep env files for the variable name). Never print a value, read one back, or ask the user to paste one into chat.
- **Data access order.** Use the Future AGI MCP tools when they're connected (call `whoami` first to confirm the org and workspace). Fall back to the SDK, then to the REST API.
- **Spend and shared state need a yes.** Get explicit approval before anything that uses model credits or changes what teammates see: running evals, prompts, simulations or optimizations; turning on continuous eval tasks; creating, updating or deleting shared objects.
- **Evidence over anecdote.** Count before concluding, state the time window, and link every object you create or cite.
<!-- END shared/ground-rules.md -->

## Use case specific references

- tested queries to copy - two versions or periods with a noise check, tools and steps, slow requests, conversations by length, new users, users by share, eval pass rate with coverage - and the JSON for cut-off answers and for the second check: [references/recipes.md](references/recipes.md)
- the columns, which SQL is refused and what to write instead, error messages, limits, the REST route: [references/sql-rules.md](references/sql-rules.md)
- credentials, MCP/SDK/REST access, packages, docs access: [references/platform.md](references/platform.md)

If a tool named here is not in your list, find it with `search_tools` and call it through `run_read_tool`. `references/sql-rules.md` has the columns, so you don't need the long `get_sql_catalog`.

## 1. Pick the source

| The user wants | Use |
| --- | --- |
| A count, share, ranking, percentile or comparison in one project, up to 31 days | `run_sql` |
| Several projects at once, more than 31 days, datasets or simulations, or a split by environment, release, tag or prompt version | `query_dashboard_metrics` (names from `list_dashboard_metrics`). For one row per project and month: `granularity` `month` and a breakdown by `project` |
| How often one kind of failure or error message happens | `list_error_clusters`: it groups by cause and counts traces and users over the issue's whole life. For your window, count the traces of `list_error_cluster_traces` by `timestamp`. Only traces that Error Feed scanned (a project's rate starts at 0%) or an eval scored are in it: say "at least", and don't read an empty list as no failures. SQL has no error text. If the tool is disabled, read failed steps with `list_spans` and say how many you read |
| Who said or asked something | `search_traces` or `list_spans`, then `get_trace` |
| How many answers were cut off at the token limit | `query_dashboard_metrics`: the JSON is in the recipes. SQL can't see it |
| The Future AGI bill; calls through the gateway | `get_usage_overview` (disabled or missing: the Usage page in the app, or `GET /usage/v2/usage-overview/?period=YYYY-MM`); `get_gateway_analytics` |

`run_sql` needs a project with `trace_type` `observe` in `list_projects`; others answer "Project not available". `start` is included, `end` is not, and an offset such as `+05:30` works.

Reading the answer: if `state` is `queued` or `running`, call `get_sql_result` with the job `id` and the `project_id`. `failed` comes back as a normal answer with the reason in `error`. Send one query at a time: each person has one slot, and a parallel call gets `sql_slot_busy`. To stop a query, call `cancel_sql` with the same `id` and `project_id`.

## 2. Look at the shape of the data

A request is a trace, a model or tool call is a span, a conversation is a session. "Error rate" means failed requests ÷ requests unless the user says otherwise. Run this once per project; it decides how you may write every later query:

```sql
SELECT name, coalesce(nullIf(attrs_string['fi.span.kind'], ''), nullIf(attrs_string['gen_ai.span.kind'], ''), nullIf(attrs_string['openinference.span.kind'], ''),
    nullIf(attrs_string['traceloop.span.kind'], ''), attrs_string['gen_ai.operation.name']) AS kind,
  count() AS spans_n, uniqExact(trace_id) AS requests,
  countIf(status = 'ERROR') AS errors, countIf(model != '') AS with_model,
  countIf(total_tokens > 0) AS with_tokens, countIf(total_tokens > 0 AND cost = 0) AS unpriced,
  countIf(session_id IS NULL) AS no_session, countIf(user_id IS NULL) AS no_user,
  min(start_time) AS first_at, max(start_time) AS last_at
FROM spans GROUP BY name, kind ORDER BY spans_n DESC LIMIT 40
```

If a limit stops it, leave out `kind`: the attributes are usually the largest column by far. For the same reason leave the version line out of step 3 when you don't need it.

| You see | Then |
| --- | --- |
| Errors on rows without a model (tools, the root) | "Errors by model" over spans is about 0. Build one row per request (step 3) |
| A model on an agent row and on the model rows under it | Calls are counted twice, and the error rate of the calls is wrong too. Select model calls by `name`. `total_tokens > 0` is no substitute: a failed call often has no tokens, so its error disappears |
| Tokens on both as well | The agent row repeats the usage of its calls, and every sum is double. Leave that name out: `sumIf(cost, name != 'invoke_agent')` |
| `unpriced` above 0 | That cost is unknown, not zero. Give the total as "at least". Only where `attrs_string['fi.cost.kind']` is `provider_reported` was the call really free |
| `no_session` or `no_user` above 0 | The id is stored only on the spans that carry it, often just the root. Take it per request with `any(user_id)`, then group; `sum(cost) ... GROUP BY user_id` over spans loses the cost of the other steps. Requests without any id are missing: say how many |
| `first_at` or `last_at` well inside the window | Data is missing or a day is not complete. Compare rates per day or hour, not totals |
| No version, plan or region | It's an attribute, often on the root span only. Find its key with `list_trace_properties` |

## 3. One row per request, then group

Version and customer sit on the root span, the model and the cost on its children, the error on a tool. Only a row per trace has them together:

```sql
WITH t AS (
  SELECT trace_id,
    argMin(status, (start_time, -latency_ms)) = 'ERROR' AS failed,  -- the root span: first to start, longest on a tie
    max(status = 'ERROR') AS any_error,
    argMin(latency_ms, (start_time, -latency_ms)) AS ms,
    sumIf(cost, name != 'invoke_agent') AS usd,  -- the agent row that repeats usage, if you have one
    max(model) AS model_name, uniqExactIf(model, model != '') AS models_n,
    max(attrs_string['app.version']) AS version  -- your attribute
  FROM spans GROUP BY trace_id
)
SELECT model_name, count() AS requests, sum(failed) AS failed_n, sum(any_error) AS any_error_n,
  round(100 * sum(failed) / count(), 1) AS failed_pct, max(models_n) AS most_models,
  round(quantile(0.5)(ms)) AS p50_ms, round(quantile(0.95)(ms)) AS p95_ms, round(sum(usd), 4) AS total_usd
FROM t GROUP BY model_name ORDER BY failed_pct DESC
```

- SQL has no parent span column, hence the `argMin`. If spans come from machines with different clocks, use the root's name instead: `maxIf(latency_ms, name = '...')`. A long request that began before `start` shows only its later steps, so a later step passes for the root.
- `failed` is the request, `any_error` is any step in it. If they differ, the agent recovered from some errors, or it hides them. Say which one you quote. A failed request in a model's row doesn't mean that the model failed: look at which step has the errors.
- If `most_models` is above 1, one model name per request is wrong: rank model calls instead.
- For a trend, add `min(start_time) AS at` to `t` and group by `toDate(at)`, `toHour(at)` or `toDayOfWeek(at)`. For the user's local time write `toDate(at, 'Asia/Kolkata')`.

## 4. Traps: a wrong number and no error

| Trap | Do this |
| --- | --- |
| `first_seen` in `sessions` and `users` is not the first time: every new batch of spans writes it again. In a window you get the ones whose **latest** batch was stored in it | Never count from them. Count active ones with `uniqExact(session_id)` or `uniqExact(user_id)` on `spans`. New ones: see the recipes |
| A missing key in `attrs_number` reads as 0 (average order 17 instead of 149) | `avg(if(mapContains(attrs_number, 'k'), attrs_number['k'], NULL))` |
| `passed` is null when the evaluator itself failed (`error = 1`) | `avg(passed)` skips those rows. `countIf(passed = 1) / count()` blames the agent for them |
| `eval_results` is windowed by when the score was written, not by when the trace ran | After a backfill, join `spans` and group by `start_time`, with a window that covers both dates |
| An eval scored only a part of the traffic (18% of one version, 100% of the next) | Print judged ÷ eligible per group. `list_eval_tasks` has the `sampling_rate`, the filters and the start |
| A join on the trace alone repeats rows (1,082 scores became 4,237) | Join spans on span **and** trace. Never sum cost after a join: aggregate first |
| An attribute that is true/false or a list is not in SQL at all, and its key reads as an empty text | Split by it with `query_dashboard_metrics` (true/false: `attribute_type` `boolean`), or filter in `list_spans` |
| `toDateTime('2026-12-28 10:00:00')` is read in the server's time zone | Write `toDateTime('2026-12-28 10:00:00', 'UTC')` |

One trap does fail, on some servers only with "Query failed": `spans.trace_id` is a String, but `traces.id` and the `trace_id` of `eval_results` and `annotations` are UUIDs, and `ON` takes plain columns only. Write `toString(trace_id) AS trace_key` in a CTE and join on that.

## 5. Comparing two groups or periods

1. If the traces carry a version, split by it and not by the release time: during a rollout both versions run. Otherwise take the same number of full days and the same weekdays.
2. Check the mix. If the share of a model, plan or language moved, compare inside each group; the total can move while no group does.
3. Check that it isn't noise, with the `z` of the two-version query in the recipes. Below about 100 requests a p95 rests on five of them: give the median and the count.
4. If the mean moved and the median didn't, a few requests did it, often a loop. Open the largest one.
5. A version that came with more failures has not been shown to cause them: a tool, the traffic or the model may have changed the same week. Look for the failure in calls of the old version after the release. If there are none, don't promise that a rollback brings the old rate back.

## 6. Check every number a second way

A number from one query is not finished. For requests, one call to `query_dashboard_metrics` is enough (at most five metrics in a call; if `query_status` is `pending`, send it again). For an eval pass rate use the JSON in the recipes, because it counts by other rules than SQL. `filter_value` is the kind of the root span from step 2, in lower case:

```json
{"project_ids": ["<project_id>"], "granularity": "month",
 "time_range": {"custom_start": "2026-12-18T00:00:00Z", "custom_end": "2026-12-25T00:00:00Z"},
 "metrics": [{"name": "trace_count", "type": "system_metric", "aggregation": "count_distinct"},
             {"name": "error_rate", "type": "system_metric", "aggregation": "avg"},
             {"name": "latency", "type": "system_metric", "aggregation": "p95"}],
 "filters": [{"column_id": "span_kind", "filter_config": {"filter_type": "text", "filter_op": "equals", "filter_value": "agent", "col_type": "SYSTEM_METRIC"}}]}
```

- It should match to the digit if each request has exactly one span of that kind: `error_rate` (in percent) is then failed requests ÷ requests. `latency` always counts root spans only. For the same p95 write `quantileExact` in SQL, because `quantile` interpolates.
- Without the filter, `error_rate` is the share of failed **spans** (6.2% where 10.6% of requests failed). That is the usual reason why "the dashboard" and "the logs" disagree.
- For `cost`, `tokens`, `session_count` and `user_count` leave the filter out: with it, or split by an attribute that only the root span has, cost and tokens are normally 0. One exception: if an agent row repeats usage (step 2), cost and tokens are double here too (16.63 instead of 8.31), and two wrong numbers agree. Then use `filter_value` `llm`.

If they still differ, compare unit, filter and window, and report the gap as open if you can't prove the cause. Then open one trace from the worst group with `get_trace` and confirm that it is what the row says.

## Answer

Start with the number in one sentence, with its unit, window (UTC) and count: "10.6% of requests failed (254 of 2,400, 1 to 28 December UTC)". Then a table with the denominator as a column, what the number leaves out (no price, no session, not scored, days without data), how you checked it, and one or two trace links. Mark groups that are too small to rank, and don't call one group worse on a gap that is within noise. In a report or ticket that others read, name end users by the UUID in `user_id`, because the app's own id can be an email address or a phone number, and don't quote what they wrote. If the user now asks why, go on with the `futureagi-investigate` skill. If they want to see it every week, offer a dashboard widget; it's shared, so ask first.
