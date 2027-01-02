---
name: futureagi-monitoring
description: Create and tune alerts and dashboards on Future AGI for a live LLM app, and prove that the alert arrives. Use to be warned, paged or emailed when a number crosses a limit, for alerts that fire too often or never, or to build a dashboard, widget or tile.
---

# Production monitoring

You leave the user with a few alert rules that each have a limit taken from their own data, a person who acts, and proof that the message arrives. Future AGI accepts many rules that can never fire, or that tell nobody, without an error. So a rule counts as done only when its tests have fired and the recipient has the message. If a tool named here is not in your list, find it with `search_tools`.

**Another job?** Load that skill instead, if it is installed - one number now: `futureagi-sql-analytics`; scoring live traffic without an alert: `futureagi-evals`; why the number moved: `futureagi-investigate`.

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

- what each metric measures, its unit, the fields of a rule, REST calls, Slack and webhook destinations, and what older servers never evaluate: [references/alert-rules.md](references/alert-rules.md)
- SQL for the baseline, the replay of a threshold, eval delay and rows per day, and the way without SQL: [references/baseline-queries.md](references/baseline-queries.md)
- credentials, MCP/SDK/REST access, packages, docs access: [references/platform.md](references/platform.md)

## Do only what was asked

| Request | Steps |
| --- | --- |
| "Alert me when X goes over Y" | 1, 3, 4, 5. Keep their limit, and show what it would have done last month |
| "Do we have an alert for X?", "why did nothing fire?" | 1, then the last table |
| "What fired, and was it real?" | In `list_fired_alerts`, read the rule name, value and limit in the `message` (they have no own fields) and the window in `time_window_start` and `time_window_end`, then run query 1 for that window. 2 failures of 3 calls can be one request that retried or the start of an outage: open the failed traces, and go to 8 if nobody has to act. The list has no date or project filter, so page until the entries are too old. A rule with `no_of_alerts` 0 never fired: last table |
| "Bump it to 8%", "mute it", "add Priya" | 1, then `update_alert_rule` with what they asked. Say in one line how often the new limit would have fired |
| "This alert keeps firing" | 8 |
| "Make or change a dashboard" | 7 |
| "Set up monitoring" | all, in order |

## 1. See what exists

Call `whoami` and `list_projects` (rules work only on projects of type `observe`), then `list_alert_rules`, `list_fired_alerts`, `list_eval_tasks` and `list_dashboards`. Change an existing rule rather than adding a second one for the same thing.

- **A rule can exist and tell nobody.** `list_alert_rules` doesn't show recipients, and on v1.68.3 and older it doesn't show the limit either. Read both with `GET /tracer/alerts/?kind=metric` (`notification_emails`, `slack_webhook_url`, `webhook_url`; the URLs are masked), or ask the user to open the alert in the app.
- `status: triggered` means that nobody resolved an old entry. It doesn't mean the problem is still there, and no message is sent when it ends.

## 2. Choose what to watch

Start with four to six rules. For each one, ask who gets it and what that person does. No answer means a chart, not an alert.

| Fear | Rule (`metric_type`) | Know this |
| --- | --- | --- |
| Requests or one step fail | `count_of_errors` with a filter on that span | There is no "error rate" metric for whole requests. Without the filter, one failed request counts once per failed span: 592 errors for 254 failed requests in our test project. For "over 5%", take 5% of the requests in a normal window as the count. If the request is one LLM or tool span, a rate below with a filter on it works |
| The model provider fails | `llm_api_failure_rates` | Share of LLM spans, 0 to 1 |
| A tool fails | `error_rates_for_function_calling` | Share of tool spans, 0 to 1 |
| Answers get slow | `span_response_time` with a filter on the request span | It's a **mean** in ms. For p95, see [alert-rules.md](references/alert-rules.md). Without the filter, fast child spans hide a slow request |
| The month gets too expensive | `daily_cost`, or `daily_tokens_spent` on v1.68.3 and older | If an agent span repeats the cost of its calls, the rule counts it twice: add `"observation_type": ["llm"]` |
| A loop burns money tonight | `token_usage`, 60 minutes | It sees the loop within the hour |
| Answers get worse, or contain or lack something (PII, a promise, an empty search result) | `evaluation_metrics` on an eval config | Needs step 6 first |
| Something nobody thought of | an Error Feed rule: `kind: error_feed`, `trigger_type: escalating` | Silent while the project's Error Feed sampling rate is 0%, the default, unless an eval creates issues. Raising it (Configure Project) spends credits. Self-hosted servers need a license |
| Traffic stops | none is reliable | An empty window has no value, so ordinary rules stay quiet. Use an uptime check outside. An anomaly rule helps only with steady traffic: [alert-rules.md](references/alert-rules.md) |

## 3. Take the baseline before the threshold

1. **See the rows.** Run query 1 in [baseline-queries.md](references/baseline-queries.md) to learn the real span names and kinds. Then open one trace.
2. **Pick the window from the volume and the incident.** With 20 rows, one failure moves a rate by 5 points. Near a 5% limit you need about 200: at a normal rate of 2%, chance alone puts 8% of the windows with 50 rows over 5%, but only 0.3% with 200. A long window is late (up to one window) and can miss: the rule looks only at its own check times, and these start when the rule is created. In our test project (4 tool calls an hour, one incident of 4 hours, limit 40%), 1 hour gave 33 alerts in 28 days. 4 hours gave 1 to 4 and always caught the incident. 6 hours missed it at a quarter of the possible start times. If no window fits, use a count, and say at which traffic it was set: when traffic doubles, normal days reach it too.
3. **Pick the limit.** Put `critical` above the worst normal window and at a level where somebody would act. Leave known incidents out of "normal", but keep them for the next step.
4. **Replay it** (query 2; `daily_` metrics have their own) over 14 to 31 days, and once more with the start moved by half a window: how many alerts, how many separate incidents. Aim for at most one alert a week, and it must catch the incidents the user remembers. Show both numbers and let the user choose.

## 4. Create the rule

Show the rules in one table (what, limit, window, who, alerts in the replay) and get a yes. Then call `create_alert_rule`. If the server doesn't have it, send the same body to `POST /tracer/alerts/`.

```json
{"kind": "metric", "project": "<project ID>", "name": "Refund tool fails over 20% - payments on call",
 "metric_type": "error_rates_for_function_calling", "threshold_type": "static", "threshold_operator": "greater_than",
 "critical_threshold_value": 0.2, "alert_frequency": 60, "notification_emails": ["oncall@example.com"],
 "filters": {"span_attributes_filters": [{"column_id": "span_name", "filter_config": {"col_type": "SYSTEM_METRIC", "filter_type": "text", "filter_op": "equals", "filter_value": "issue_refund"}}]}}
```

- **5% is `0.05`.** The value `5` is accepted and never fires.
- **Always send `threshold_type`.** The default is `percentage_change`, and then `0.2` means "0.2% above last week".
- **`alert_frequency` is three things**: how often it checks, how many minutes it measures (except the `daily_` and `monthly_` metrics), and how often it repeats. A problem that lasts three hours sends 36 messages at 5 minutes and 3 at 60. A `daily_` metric stays over for up to a day: set `1440`, or one bad hour can send 24 messages.
- **Recipients:** put the owner in the name, which is the subject of the message. Warning and critical go to the same people, so make two rules if the readers differ. An update of `notification_emails` replaces the whole list. One click on Unsubscribe in a shared mailbox removes that address from the rule for everyone.
- A Slack or webhook URL is a secret. The user enters it in the app, or a script reads it from the environment. Never ask for it in chat.

## 5. Prove that it fires

A new rule is checked within about a minute, whatever its frequency. Both tests send real messages: get a yes for them, and warn the recipients.

1. **Does the message arrive?** Create `TEST delivery` with the same recipients, `count_of_errors`, `static`, `less_than`, `1000000` and `alert_frequency: 5`. It fires without any traffic, because no errors counts as 0.
2. **Does the rule see the right data?** Create a copy of the real rule, but with `static`, `less_than` and `1000000000000` (a smaller limit fails for tokens). It fires as soon as the window has a value, and the message shows that value (two decimals). It must match your SQL for the same window. If it doesn't, the filter or the metric is wrong. If nothing fires while there is traffic, the rule finds no rows: see the last table.
3. For each test, find the entry in `list_fired_alerts` **and** ask the recipient whether the message came. The entry records the breach, not the delivery.
4. Remove the test rules at once, or they repeat: `DELETE /tracer/alerts/metric/<id>/`, or `update_alert_rule` with `alert_kind: metric`, `alert_id` and `enabled: false`.

## 6. Score live traffic within the budget

Use an evaluator that was checked against human labels (the `futureagi-evals` skill). An alert on an unchecked judge wakes people for nothing.

1. **Find the config.** The task takes IDs from `list_eval_configs`, not template IDs. If the evaluator isn't there, make a config with `create_eval_config`.
2. **Price it.** Scores per day = matching rows per day × evals × `sampling_rate` / 100. Multiply by the [price per score](https://docs.futureagi.com/docs/billing/reference/pricing). To check the price, get a yes, score past rows with a `historical` task and `spans_limit: 100`, and read `spend_this_week_usd` ([alert-rules.md](references/alert-rules.md)).
3. **The budget gives the highest rate, noise gives the lowest.** A pass rate moves by about ±2√(p(1−p)/n) by chance: at 95%, ±10 points with 20 scores in the window, ±4 with 100, ±2 with 400. If the budget can't pay for enough scores, use a 1-day window, narrow the filter or take a cheaper evaluator. Run code checks for safety on 100%.
4. **Start it** after a yes: `create_eval_task` with `run_type: continuous`, the `filters` that match only the rows you priced (for example `{"observation_type": ["llm"]}`; without them every span is scored and billed), `sampling_rate` as a percentage (`10`, not `0.1`), and, if the tool has it, `weekly_spend_limit_usd` at about twice the estimate. At that limit scoring stops until Monday (UTC) and the alert goes silent, so tell the user. Later, check that scores arrive; `get_eval_task` shows `status` and `failure_reason`.
5. **Add the alert**: `evaluation_metrics` with `metric` set to the eval **config** ID. For pass/fail evals check the direction: without `threshold_metric_value` the value is the **failed** share (table in [alert-rules.md](references/alert-rules.md)). A score belongs to the time of its span, so a late score is never counted. Use 60 minutes or more, and at least ten times the delay (query 3). "Tell me every time the bot does X" is a `Failed` share `greater_than` `0` at 100% sampling: every false alarm of the judge then sends a message too.

## 7. Build a small dashboard

One chart per rule plus traffic, six at most. A dashboard belongs to the whole workspace, so get a yes before you add, change or delete.
1. **Build.** `create_dashboard`, then `create_dashboard_widget` for each chart, with the project and rows of the rule, `granularity: day` and `"time_range": {"preset": "30D"}`. Take names from `list_dashboard_metrics`. Show latency as p95 here, because the alert can't, and split cost by model.
2. **Know what misleads.** `error_rate` is in percent, not 0 to 1, and by model it's near 0 if the errors are on tools. `latency` covers only root spans, so a filter on retriever or LLM spans usually leaves it empty, and a split by model works only if the root span has a model. Use `run_sql` for those numbers.
3. **Check.** Run every widget with `query_dashboard_widget`: a wrong filter value gives an empty chart, not an error, and `query_status: pending` means repeat the call. Compare one point with your baseline.
4. **Change or delete.** Read the chart first with `get_dashboard_widget`: a new `query_config` replaces the whole old one. A deleted dashboard can't be restored, so list what is on it before `delete_dashboard`.

## 8. Quiet a noisy alert

Page through `list_fired_alerts`, group by the rule name in `message`, and join entries whose windows touch: that is one incident. Ask how many incidents led to an action.

| What you see | Change |
| --- | --- |
| Many entries, few incidents | A longer `alert_frequency` |
| One or two bad rows in a small window | A longer window, or a count |
| Fires at the same hour every day | `static` instead of `percentage_change`, or a 1-day window |
| One known customer, test or batch job | A filter that leaves it out. `not_equals` on an attribute also drops every span that lacks the attribute, so check the row count |
| Real, but nobody acts | Mute or delete the rule, and keep the chart |

Replay the new setting over the same weeks. It must still catch every incident that mattered. Show both counts, and after a yes change it with `update_alert_rule` (or `PATCH /tracer/alerts/metric/<id>/`). If the filter or metric changed, repeat test 2 of step 5. A mute has no end date: if the user wants quiet until Monday, mute it, say so, and agree who unmutes it. To acknowledge old entries, see the REST table in [alert-rules.md](references/alert-rules.md).

## Why did nothing fire? Check in this order

| Check | Sign |
| --- | --- |
| No rule on this project and metric, or it's muted | `list_alert_rules` |
| It fired and told nobody | An entry in `list_fired_alerts`, no recipient on the rule |
| Wrong unit or direction | A limit of 1 or more on a rate |
| The mean or a long window hid it | The replay for that hour is below the limit |
| No rows, late scores, or scoring stopped | Query 1 or 3 is empty for that window; `get_eval_task` shows a task that is paused, failed or at its weekly limit |
| The server never evaluates this kind of rule | The version limits in [alert-rules.md](references/alert-rules.md) |

## Report

One table: rule, limit, window, recipient, alerts in the replay, tested (delivery and data). Then the monthly cost of scoring, the dashboard link, what is **not** watched, and a date in about two weeks to look at the alerts again.
