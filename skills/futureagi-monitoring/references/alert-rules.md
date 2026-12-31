---
name: futureagi-monitoring-alert-rules
description: Reference for Future AGI alert rules - what each metric measures and its unit, rule fields, REST calls and a Slack script that keeps the webhook secret, eval and Error Feed rules, task spend, and rules that older servers save but never evaluate.
---

# Alert rules in detail

Checked against the platform source of release v1.68.3 (28 December 2026) and the development version after it. The docs describe both as one. Docs: https://docs.futureagi.com/docs/observe/features/alerts

## What a check does

Once a minute the server starts the check of every rule that is due. The check computes **one number** over the last `alert_frequency` minutes, by the start time of the spans, and compares it with the limit. If it's over, the server writes an entry and sends the message, at every check, for as long as it stays over. There is no cooldown, no "all clear" message, and no minimum number of rows. Spans that arrive after the check of their window are never counted.

| `metric_type` | Measures | Unit | Window without rows |
| --- | --- | --- | --- |
| `count_of_errors` | spans with status `ERROR` | count | 0, so `less_than` fires |
| `llm_api_failure_rates` | failed share of `llm` spans | 0 to 1 | no value |
| `error_rates_for_function_calling` | failed share of `tool` spans | 0 to 1 | no value |
| `error_free_session_rates` | share of sessions without any failed span; use `less_than` | 0 to 1 | no value |
| `span_response_time`, `llm_response_time` | mean latency of all matching spans, or of the `llm` spans | ms | no value |
| `token_usage` | tokens in the window | count | no value |
| `daily_tokens_spent`, `monthly_tokens_spent` | tokens in the last 24 hours, or 30 days | count | no value |
| `daily_cost` | cost in the last 24 hours | US dollars | no value |
| `evaluation_metrics` | mean score, or the share of one choice | the eval's own scale, or 0 to 1 | no value |

"No value" means that the check is skipped and nothing fires, in either direction. `service_provider_error_rates` counts providers **without** errors in v1.68.3 and providers **with** errors later, so use `llm_api_failure_rates` instead.

## What a rule can't do

Say it before the user counts on it:

- **Each user, customer or model on its own.** A rule has one number for its project and filter. For "any one user over $20", run a `run_sql` check on a schedule, or give each customer a gateway key with its own budget (the `futureagi-gateway` skill).
- **p95.** Only the mean. "p95 over 8 s" means that more than 5% of requests take longer than 8 s, and no rule measures that share. Offer two things: p95 on the dashboard, and a rule that fires when at least one request in the window was that slow. For it, use `span_response_time` `greater_than` `8000` and add this to the filter on the request span: `{"column_id": "latency_ms", "filter_config": {"col_type": "SYSTEM_METRIC", "filter_type": "number", "filter_op": "greater_than", "filter_value": 8000}}`. Replay it, because one slow request is normal in many apps.
- **"Only if there were at least 50 requests".** Use a count or a longer window.
- **SMS, phone calls, Discord.** Slack URLs must be on `hooks.slack.com`, and a webhook sends a fixed JSON body, so other tools need a small relay. For a phone call, the shortest way is an email address of the paging tool, if it has one, as recipient.
- **Calls that are only in the gateway log.** A rule sees the spans of one Observe project.

"Over 5% for 10 minutes" does work: `alert_frequency: 10` measures exactly that.

## Saved, but never evaluated

The server accepts these rules and shows them as `healthy`. v1.68.3 doesn't evaluate them; newer versions do:

- `threshold_type: anomaly_detection`, on any metric
- `metric_type: daily_cost`. Use `daily_tokens_spent` instead: limit in tokens = budget in dollars ÷ the average cost per token of the last weeks. It drifts when the model mix changes
- feedback scores (`annotation_score`)
- `pagerduty_routing_key` and the Dynatrace fields as a destination. Use a webhook, or see https://docs.futureagi.com/docs/integrations/export/pagerduty

How to tell: for a metric, test 2 of the skill doesn't fire. For an anomaly rule, read the rule: `last_checked_at` moves and `last_evaluation_at` stays empty.

Where it works, `anomaly_detection` learns from the last 7 windows (it needs at least 3), sends once when the value leaves the normal range and not again while it stays outside, and never sends on its first check. So `token_usage` with `less_than` can catch "traffic stopped", but only if traffic is steady. The lower edge is the mean minus 3 standard deviations. With uneven traffic it falls below 0, and then a full stop never crosses it. In our uneven test project with 60-minute windows, a full stop would have been noticed in only 273 of 472 hours.

## Fields

| Field | Know this |
| --- | --- |
| `threshold_type` | Default `percentage_change`. Send `static` |
| `critical_threshold_value` | Needed for `static` and `percentage_change`. `warning_threshold_value` is optional and must be the milder one |
| `alert_frequency` | Minutes, at least 5, default 60 |
| `auto_threshold_time_window` | Minutes of history for `percentage_change`. Default 10080 (7 days) over the API, but 5 minutes in the app's form |
| `filters` | `{"observation_type": ["agent"]}` and `span_attributes_filters`. Any other key is saved and ignored. `not_equals` keeps only spans that have the attribute |
| `notification_emails` | At most 5. An empty list is accepted, and then nobody hears of it. Email and `slack_webhook_url` together work over the API; the app's form keeps only one |
| `name` | Unique in the project |

`percentage_change` compares with the mean of the whole history, nights and weekends included, so normal busy hours look like a rise. For counts and tokens, use it only with `alert_frequency` 60 or 1440: v1.68.3 compares any other window with the mean per minute, hour or day, and fires far too often.

## An alert on an eval score

`metric_type: evaluation_metrics`, `metric` = the ID from `list_eval_configs` (a template ID is refused).

| Output of the eval | Send | The value is |
| --- | --- | --- |
| score | no `threshold_metric_value` | the mean score |
| pass/fail with choices | `threshold_metric_value: "Failed"` (required) | the failed share |
| pass/fail without choices | no `threshold_metric_value` | the failed share, so "pass rate below 90%" is `greater_than` `0.1` |
| choices | the choice to watch | the share of that choice |

To read what a task has cost, `GET /tracer/public/v1/projects/<project_id>/eval-tasks/<task_id>/` returns `spend_this_week_usd`. Divide it by the number of scores (query 3 in [baseline-queries.md](baseline-queries.md)) for the real price per score.

## REST calls

Same headers as always (`X-Api-Key`, `X-Secret-Key`). The SDK can list rules but not create them (`futureagi` 0.9.0).

| Need | Call |
| --- | --- |
| All rules with recipients and `last_checked_at` | `GET /tracer/alerts/?kind=metric` |
| Create | `POST /tracer/alerts/` with `kind`; returns the saved rule |
| Change, mute, unmute | `PATCH /tracer/alerts/metric/<id>/`, for example `{"enabled": false}` |
| Mute several | `POST /tracer/user-alerts/bulk-mute/` with `{"ids": [...], "is_mute": true}` |
| Delete | `DELETE /tracer/alerts/metric/<id>/` |
| Acknowledge entries | `POST /tracer/user-alert-logs/resolve/` with `{"log_ids": [...]}`. The rule still fires again |
| Entries of one rule | `GET /tracer/user-alert-logs/<id>/list/` |
| Dry run, nothing saved | `POST /tracer/user-alerts/preview/` with the rule without `kind`; read `fire_count` and `evaluated_count`. It covers 168 windows and at most 7 days, so a 10-minute rule sees only 28 hours. If `reason` is set, nothing was tested. v1.68.3 doesn't have it |

**Read the saved rule back.** `POST /tracer/alerts/` drops fields it doesn't know without an error. `webhook_url` is one of them: the rule is saved with no destination. Create webhook rules in the app or with `POST /tracer/user-alerts/` (same body without `kind`; it returns no ID).

A Slack rule without the secret in the chat. The user sets `ALERT_SLACK_WEBHOOK` in the shell first:

```python
import json, os, urllib.request

rule = {"kind": "metric", "project": os.environ["PROJECT_ID"], "name": "LLM calls fail over 5% - platform on call",
        "metric_type": "llm_api_failure_rates", "threshold_type": "static", "threshold_operator": "greater_than",
        "critical_threshold_value": 0.05, "alert_frequency": 60, "slack_webhook_url": os.environ["ALERT_SLACK_WEBHOOK"]}
request = urllib.request.Request(
    os.environ.get("FI_BASE_URL", "https://api.futureagi.com") + "/tracer/alerts/", data=json.dumps(rule).encode(), method="POST",
    headers={"X-Api-Key": os.environ["FI_API_KEY"], "X-Secret-Key": os.environ["FI_SECRET_KEY"], "Content-Type": "application/json"})
saved = json.load(urllib.request.urlopen(request))["result"]
print(saved["id"], saved["enabled"], bool(saved["slack_webhook_url"]))
```

It must print the ID and `True True`. The server masks the URL when you read the rule, so it can't be copied from there: use this script for the two test rules too.

## Error Feed rules

They watch for new kinds of failure instead of a number: `kind: error_feed` with `trigger_type` `new_issue`, `escalating`, `severity_reached` (plus `severity_threshold`) or `occurrences_crossed` (plus `occurrence_threshold`). Recipients are `email_enabled` with `email_recipients` (at most 10), or a connected Slack channel. `cooldown_seconds` (default 3600) limits repeats for each issue. Test one with `POST /tracer/alerts/error_feed/<id>/test/`. Status 402 means that the plan or license has no Error Feed. Guide: https://docs.futureagi.com/docs/error-feed/guides/alert-rules
