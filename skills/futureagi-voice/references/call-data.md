---
name: futureagi-voice-call-data
description: The fields of a voice call in Future AGI by provider (Vapi, Retell, Bland, ElevenLabs, LiveKit, Pipecat), with units, trace filters and checked SQL - what a project holds, the slow stage of a reply, delay per call and per turn, interruptions and hang-ups.
---

# Call data

Each call is one root span of kind `CONVERSATION`. Its numbers are span attributes: `attrs_number['<name>']` in `run_sql`, a `SPAN_ATTRIBUTE` filter in `search_traces` and `list_spans`.

## First: what does this project hold?

```sql
SELECT name, count() AS spans,
  countIf(mapContains(attrs_number, 'call.duration')) AS calls,
  countIf(mapContains(attrs_number, 'avg_agent_latency_ms')) AS with_reply_delay,
  countIf(mapContains(attrs_number, 'ai_interruption_count')) AS with_interruptions,
  countIf(mapContains(attrs_string, 'fi.simulation.origin')
    OR mapContains(attrs_string, 'fi.simulator.call_execution_id')) AS simulated,
  round(quantile(0.5)(latency_ms)) AS span_p50_ms, round(quantile(0.95)(latency_ms)) AS span_p95_ms
FROM spans GROUP BY name ORDER BY spans DESC LIMIT 30
```

- **`calls` is 0 on every row**: the agent sends traces, not calls. You can still name the slow stage: compare `span_p95_ms` of the speech-to-text, model and text-to-speech spans. That is the time each stage worked, not the pause that the caller heard. For the pause, the agent needs the wrapper in the tracing reference.
- **`calls` is above 0 and another column is 0**: this source does not send that number. Say so, do not report 0.
- Fields with other names: `SELECT mapKeys(attrs_number) AS fields, count() AS spans FROM spans GROUP BY fields ORDER BY spans DESC LIMIT 20`, and the same for `attrs_string`.

## What each source gives

| Question | Field | Vapi | Retell | Bland, ElevenLabs | Own agent with the wrapper |
| --- | --- | --- | --- | --- | --- |
| Reply delay, mean of the call (ms) | `avg_agent_latency_ms` | yes | yes | no | yes |
| Parts of the delay, mean (ms) | `endpointingLatencyAverage`, `transcriberLatencyAverage`, `modelLatencyAverage`, `voiceLatencyAverage`, `turnLatencyAverage` | yes | p50 to p95 for each stage in `latency`, see the SQL | no | child spans |
| Parts of the delay, each turn (ms) | `performance_metrics.turn_latencies.<n>.` + `endpointing_latency`, `transcriber_latency`, `model_latency`, `voice_latency`, `turn_latency` | yes | no | no | child spans |
| Agent cut the caller off | `ai_interruption_count` | yes | yes | no | no |
| Caller cut the agent off | `user_interruption_count` | yes | yes | no | yes |
| Vapi's own two counts, **named the other way round** | `numUserInterrupted` (agent cut in), `numAssistantInterrupted` (caller cut in) | yes | no | no | no |
| Time to stop when cut in (ms) | `avg_stop_time_after_interruption_ms` | yes | no | no | no |
| Agent speech / caller speech | `call.talk_ratio` | yes | yes | no | yes |
| Length (s), turns | `call.duration`, `call.total_turns` | yes | yes | yes | yes |
| Why it ended | `ended_reason` | yes | yes | no | set it yourself |
| What the provider charged | | `cost_breakdown.total`, dollars | `combined_cost`, cents | no | no |
| Recordings | `conversation.recording.` + | `stereo`, `mono.combined`, `mono.customer`, `mono.assistant` | `stereo`, `mono.combined` | `mono.combined` | what you set |

- "No" means the provider's log does not carry it. Say so in the report. Do not estimate it.
- The `cost` column is not the provider's bill, and `latency_ms` is the length of the call.
- An interruption is any overlap between two neighbouring turns. A "yes" or "mm-hm" over the agent counts.
- A Vapi call whose messages have no duration gets no `avg_agent_latency_ms`, but 0 interruptions. Count interruptions only on calls that also have the reply delay.
- On an open-source self-hosted install, Vapi calls have no `ai_interruption_count`, `user_interruption_count`, stop time, talk ratio or `avg_agent_latency_ms`. Use Vapi's own two counts and `turnLatencyAverage`.
- `attrs_string` also holds the transcript, the raw provider log and phone numbers. Select single keys, never the whole map.

## Find single calls

`search_traces` covers the last 30 days unless you filter on `start_time`. Calls where the agent cut in more than twice:

```json
{"project_id": "<project>", "page_size": 20,
 "filters": "[{\"column_id\":\"ai_interruption_count\",\"filter_config\":{\"col_type\":\"SPAN_ATTRIBUTE\",\"filter_type\":\"number\",\"filter_op\":\"greater_than\",\"filter_value\":2}}]",
 "attribute_keys": "[\"call.duration\",\"avg_agent_latency_ms\",\"ended_reason\"]"}
```

`filters` and `attribute_keys` are JSON text. `simulation_filter: "only"` shows the simulated calls instead of the real ones.

## SQL

Each query passes the checks of `run_sql` and gives the right numbers on sample rows in ClickHouse. `run_sql` needs `project_id`, `start` and `end`, at most 31 days apart. Read `state` and `error` before the rows; when it returns only a job ID, poll `get_sql_result`. `quantileIf`, `arrayJoin` and `arrayMax` are refused, so filter in `WHERE`. Add the two `NOT mapContains(...)` lines to every query over calls. For before and after a change, group by `if(start_time < toDateTime('2026-12-10 00:00:00'), 'before', 'after')` over equal windows and compare rates, because volume moves.

Which stage got slower, by day (Vapi):

```sql
SELECT toDate(start_time) AS day, count() AS calls,
  round(quantile(0.5)(attrs_number['turnLatencyAverage'])) AS turn_p50,
  round(quantile(0.95)(attrs_number['turnLatencyAverage'])) AS turn_p95,
  round(avg(attrs_number['endpointingLatencyAverage'])) AS endpointing,
  round(avg(attrs_number['transcriberLatencyAverage'])) AS stt,
  round(avg(attrs_number['modelLatencyAverage'])) AS llm,
  round(avg(attrs_number['voiceLatencyAverage'])) AS tts
FROM spans
WHERE mapContains(attrs_number, 'turnLatencyAverage') AND mapContains(attrs_number, 'modelLatencyAverage')
  AND NOT mapContains(attrs_string, 'fi.simulation.origin')
  AND NOT mapContains(attrs_string, 'fi.simulator.call_execution_id')
GROUP BY day ORDER BY day
```

The same for Retell. The stages are JSON text, and a stage that is missing reads as 0 (a speech-to-speech model has `s2s` and no `asr`, `llm` or `tts`). Retell leaves out the way over the network, so the caller waits longer than `e2e`:

```sql
SELECT toDate(start_time) AS day, count() AS calls,
  round(quantile(0.5)(JSONExtractFloat(attrs_string['latency'], 'e2e', 'p95'))) AS worst_turns_ms,
  round(quantile(0.5)(JSONExtractFloat(attrs_string['latency'], 'asr', 'p95'))) AS stt,
  round(quantile(0.5)(JSONExtractFloat(attrs_string['latency'], 'llm', 'p95'))) AS llm,
  round(quantile(0.5)(JSONExtractFloat(attrs_string['latency'], 'tts', 'p95'))) AS tts
FROM spans
WHERE JSONHas(attrs_string['latency'], 'e2e', 'p95')
  AND NOT mapContains(attrs_string, 'fi.simulation.origin')
  AND NOT mapContains(attrs_string, 'fi.simulator.call_execution_id')
GROUP BY day ORDER BY day
```

The p95 **turn** on Vapi. Repeat the `UNION ALL` part for each turn number, up to the longest call (30 fit in one query):

```sql
WITH calls AS (
  SELECT attrs_number FROM spans WHERE mapContains(attrs_number, 'call.duration')
    AND NOT mapContains(attrs_string, 'fi.simulation.origin')
    AND NOT mapContains(attrs_string, 'fi.simulator.call_execution_id')
), turns AS (
  SELECT attrs_number['performance_metrics.turn_latencies.0.turn_latency'] AS ms FROM calls
  WHERE mapContains(attrs_number, 'performance_metrics.turn_latencies.0.turn_latency')
  UNION ALL
  SELECT attrs_number['performance_metrics.turn_latencies.1.turn_latency'] AS ms FROM calls
  WHERE mapContains(attrs_number, 'performance_metrics.turn_latencies.1.turn_latency')
)
SELECT count() AS turns, round(quantile(0.5)(ms)) AS p50, round(quantile(0.95)(ms)) AS p95 FROM turns
```

The turns of a LiveKit agent, in seconds (Pipecat: `turn.user_bot_latency_seconds`):

```sql
SELECT count() AS turns, round(quantile(0.5)(attrs_number['lk.e2e_latency']), 2) AS p50_s,
  round(quantile(0.95)(attrs_number['lk.e2e_latency']), 2) AS p95_s
FROM spans WHERE mapContains(attrs_number, 'lk.e2e_latency')
```

The slowest calls to open: select `trace_id` and `attrs_number['turnLatencyAverage'] AS turn_ms` with the same `WHERE`, then `ORDER BY turn_ms DESC LIMIT 10`. To see if calls with more interruptions fail more, join `eval_results`: its `trace_id` is a UUID, so select `toUUIDOrNull(trace_id)` in a CTE first, and keep `error = 0`.

Fields of a simulated call, with their units: https://docs.futureagi.com/docs/environments/reference/call-metrics
