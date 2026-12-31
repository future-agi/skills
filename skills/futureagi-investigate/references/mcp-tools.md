---
name: futureagi-investigation-tools
description: Future AGI MCP tools for investigation by tier - orient, record reads, aggregates - with the parameters and response-size traps that matter.
---

# Investigation tools

These tools come from the hosted MCP server (`https://api.futureagi.com/mcp`). The live server is the source of truth: read each tool's input schema before the first call. The `cookbook/mcp` docs page names some older tools (`get_span_tree`, `analyze_project_traces`, `add_trace_tags`, `submit_trace_scores`) that the current catalog doesn't expose. Use the tools below.

## Orient

| Tool | Use |
| --- | --- |
| `whoami`, `list_workspaces` | Confirm the org and workspace before reading anything |
| `list_projects` | Find the project ID. Projects have a type (observe or experiment) |
| `list_error_clusters` | Grouped issues. Filter by `status` (`escalating`, `for_review`, `acknowledged`, `resolved`), `severity`, `source` (`scanner`, `eval`), `fix_layer` and `time_range_days`; `search` also finds the group. Sort by `error_count`, `unique_traces`, `severity`, `last_seen` or `first_seen` |
| `list_fired_alerts`, `list_alert_rules` | What's alerting, and what's configured to alert |
| `get_usage_overview` | Org usage and cost |

## Read records (single items)

| Tool | Use |
| --- | --- |
| `get_error_cluster`, `get_error_cluster_overview` | Cluster detail. The overview adds the failing-vs-passing pattern summary, daily counts and representative traces. **Start with `rep_limit: 3`, and use 1 if that's still too big** |
| `list_error_cluster_traces` | The traces in a cluster, paginated (`limit`, `offset`). Use it when the overview is too large |
| `get_trace` | One trace with its span tree. Long texts are shortened, so read them with `get_span`. Accepts `project_id` |
| `get_trace_error_analysis` | The recorded error analysis for a trace (`trace_id`) |
| `get_span` | Full span payload (`id` alone; an older server refuses `trace_id` or `project_id` without the rest of its selector) |
| `get_session` | A conversation across traces (`id`) |

## Search and aggregate

| Tool | Use |
| --- | --- |
| `search_traces` | Trace search by `project_id`, `session_id`, time window and `filters`. `attribute_keys` selects which custom attributes come back |
| `list_spans` | Span search by `project_id`, `user_id` and `filters` |
| `list_sessions` | Session search by `project_id` and `user_id` |
| `list_trace_properties`, `list_dashboard_metrics` | Discover the metrics and dimensions you can filter or group on (`category`: system, eval, annotation, custom attribute) |
| `get_dashboard_filter_values` | The valid values for a dimension before you filter on it |
| `run_sql` | Exact counts, shares, rankings and percentiles in one project (the `futureagi-sql-analytics` skill) |
| `query_dashboard_metrics` | Time series and breakdowns. Requires `metrics` and `time_range`; accepts `granularity`, `filters`, `breakdowns` and `project_ids`. Responses say whether values are exact or rolled up |
| `list_dashboards`, `get_dashboard`, `query_dashboard_widget` | Read saved dashboards. To make or change one, use the `futureagi-monitoring` skill |

## Parameter traps

- `filters`, `sort_params` and `attribute_keys` on trace, span and session tools are **JSON-encoded strings**. Build the JSON, then pass it as a string.
- Paging: send `next_cursor` as `cursor` while `has_more` is true, also after a short or empty page. If the schema has `cursor_mode` (older servers), send `true` from the first page. `page_number` starts at 0, never goes together with `cursor`, and on newer servers works only with `sort_params`. A 422 `page_depth_exceeded` means you should narrow the time window rather than page deeper.
- `total_rows` can be a lower bound. Never count by paging; count with `run_sql` or `query_dashboard_metrics`.
- Big payloads: conversation-heavy traces and cluster overviews can exceed the MCP response limit. Narrow to one span (`get_span`) or reduce `rep_limit`.
- IDs: trace, span, project and cluster IDs are different namespaces. Take them from responses; never invent them.

## When MCP isn't connected

- Point the user to the MCP setup in the `futureagi` skill. One OAuth login gives you these tools.
- Meanwhile, the REST API covers the same objects with `X-Api-Key` and `X-Secret-Key` headers: https://docs.futureagi.com/docs/api
- The error feed UI: https://docs.futureagi.com/docs/error-feed/guides/investigate-an-issue

## Error feed concepts

- Severity and status: https://docs.futureagi.com/docs/error-feed/concepts/severity-and-status
- Trace error analysis: https://docs.futureagi.com/docs/error-feed/concepts/trace-error-analysis
- Error taxonomy (the categories clusters are labeled with): https://docs.futureagi.com/docs/error-feed/reference/error-taxonomy
- Root cause analysis: https://docs.futureagi.com/docs/error-feed/guides/run-root-cause-analysis
