---
name: futureagi-voice
description: Fix and test voice agents with Future AGI - Vapi, Retell, Bland, LiveKit, Pipecat, phone numbers. Use for calls that went wrong, recordings, dead air, interruptions, slow turns, misheard or mispronounced words, accents, background noise, STT, TTS or IVR.
---

# Future AGI voice agents

A transcript hides most voice failures: the pause before the answer, the agent that talks over a caller, the word that was heard wrong. Your job is to find the failure in the call itself, name the layer that caused it (turn detection, speech-to-text, model, tool, text-to-speech, telephony), and prove the fix on the same callers.

**Another job?** Load that skill instead, if it is installed - counts over many calls: `futureagi-sql-analytics`; what was said in one call: `futureagi-investigate`; scripted test users without speech problems: `futureagi-simulate`.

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

- making a LiveKit, Pipecat or self-built agent show up as calls, with a tested wrapper and the timing fields each framework writes: [references/trace-your-own-agent.md](references/trace-your-own-agent.md)
- the fields of a call by provider, their units, and SQL for latency, interruptions and hang-ups over many calls: [references/call-data.md](references/call-data.md)
- choosing evaluators that hear the recording, what each one reads, and the ones whose name misleads: [references/score-the-audio.md](references/score-the-audio.md)
- simulated callers with accents, noise and interruptions, and a fair comparison of two agent versions: [references/simulate-and-compare.md](references/simulate-and-compare.md)
- credentials, MCP/SDK/REST access, packages, docs access: [references/platform.md](references/platform.md)

## Workflow

Start at the step the request needs. "Why did this call go wrong" starts at step 3. If a tool named here is not in your list, find it with `search_tools`.

### 1. Check what is connected, and that its calls arrive

`find_connected_agent` answers the first question for Vapi and Retell (`connector`, `assistant_id`) and LiveKit (`connector`, `agent_name`, `livekit_url`). `list_agents` with `agent_type: voice` finds the rest.

**Connected does not mean that calls arrive.** Read `get_agent`: `observability_enabled` must be true, and `observe_project` names the project that holds the calls. If it is off for a Vapi, Retell or Bland agent, turn it on with `update_agent` after a yes. The stored key is used, so nobody has to send it again. The answer `managed_by_environment` means that a test environment made this agent. Then the switch is refused, and registering the same assistant again only returns this agent. Tell the user; do not delete the environment to get around it.

### 2. Get the calls in

| Where the agent runs | How its calls arrive |
| --- | --- |
| Vapi, Retell, Bland | Future AGI pulls the provider's call logs every 10 minutes. No code |
| LiveKit, Pipecat, your own STT + LLM + TTS loop | Your process sends the trace. Follow [references/trace-your-own-agent.md](references/trace-your-own-agent.md) |
| Only a phone number | No production calls can be read. Go to step 6 |

**Connect a hosted agent once, for both jobs.** Register the agent first with observability on, then build a test environment from its version. The other way round, the environment owns the agent and observability stays off, as step 1 describes.

**Keep the provider key out of the chat.** An argument of a tool call is part of the transcript. Let the user connect in the app (**Agents > New agent**, observability is on by default) or replace an old key there (agent, **Connections > Replace key**), or send the key from the shell. With approval:

```bash
jq -n --arg id "$ASSISTANT_ID" '{agent_name: "front-desk", agent_type: "voice", provider: "vapi",
  assistant_id: $id, api_key: env.VAPI_API_KEY, authentication_method: "api_key", inbound: true,
  observability_enabled: true, languages: ["en"], commit_message: "Connect front desk"}' |
curl --fail-with-body -sS "${FI_BASE_URL:-https://api.futureagi.com}/simulate/agent-definitions/create/" \
  -H "X-Api-Key: $FI_API_KEY" -H "X-Secret-Key: $FI_SECRET_KEY" \
  -H "Content-Type: application/json" --data-binary @- | jq 'if .agent then {message, exists, id: .agent.id} else . end'
```

`VAPI_API_KEY` must be exported, and it is the private key. For Retell use `provider: "retell"` with the agent ID. The app's form does not offer Bland, so send `provider: "bland"` with the pathway ID this way. **`exists: true` means that the agent was already there and that observability was not switched on**: go back to step 1. The first import also brings past calls: what Vapi or Retell still returns, or 7 days for Bland. Find one with `search_traces` on the agent's project. Nothing after 15 minutes: check the assistant ID, the key, the project and the time range. A self-hosted install that answers "Provider-import observability is unavailable" needs `COLLECTOR_SERVICE_GRANTS_ENABLED=true` on the backend and the workers. Recreate those containers (`docker compose up -d`): a restart keeps the old value. The docs say that it is off by default; in the code after v1.68.3 (December 2026), only an explicit `false` turns it off.

### 3. Measure before you listen

Read the numbers over a stated window with `run_sql` (`project_id`, `start`, `end`, at most 31 days), then open calls. It returns a job: poll `get_sql_result`. If the calls are files (an export, transcripts in a folder), do the same counts in a script; the rules of steps 3, 4 and 7 hold for them too. Four traps give a wrong answer without an error:

- **Not measured looks like zero.** In `run_sql` a missing number reads as 0, so an average over calls without the field says "0 interruptions, 0 ms". Filter each field with `mapContains` and report how many calls were measured. With that filter, `nan` means that no call was measured.
- **`latency_ms` of a call is its length**, not the reply delay. The reply delay is `avg_agent_latency_ms`, one mean per call. Its p95 is the p95 call, not the p95 turn: for turns, see the reference. On Vapi it leaves out replies that overlapped the caller, so an agent that cuts in more does not look slower. On Retell it is the provider's own number, without the network: do not compare the two providers with it.
- **Test calls count as real ones.** `search_traces` hides simulated calls, `run_sql` and live evaluation tasks do not. Exclude both marks, as below. A LiveKit, Pipecat or self-built agent sets no mark at all: see the trace reference.
- **An average hides the turn that lost the caller.** Read p95, then the slowest turn of the slowest calls.

```sql
SELECT attrs_string['ended_reason'] AS ended_reason, count() AS calls,
  countIf(mapContains(attrs_number, 'avg_agent_latency_ms')) AS measured,
  round(avgIf(attrs_number['avg_agent_latency_ms'], mapContains(attrs_number, 'avg_agent_latency_ms'))) AS reply_ms,
  round(avgIf(attrs_number['ai_interruption_count'], mapContains(attrs_number, 'ai_interruption_count')
    AND mapContains(attrs_number, 'avg_agent_latency_ms')), 2) AS agent_cut_in
FROM spans
WHERE mapContains(attrs_number, 'call.duration')
  AND NOT mapContains(attrs_string, 'fi.simulation.origin')
  AND NOT mapContains(attrs_string, 'fi.simulator.call_execution_id')
GROUP BY ended_reason ORDER BY calls DESC LIMIT 50
```

**No rows, but the project has traces?** Read `state` and `error` first: a refused or unfinished query has no rows either. If the query succeeded, the traces are not calls: the first query in [references/call-data.md](references/call-data.md) shows what the project holds, and still names the slow stage. Without `run_sql`, use `search_traces` and name the fields you need in `attribute_keys`. As a rule of thumb, not a platform limit: a reply within about a second feels natural, and after two seconds callers start to repeat themselves.

### 4. Open the call and name the layer

Read 3 to 5 bad calls and 2 good ones. `get_trace`, then `get_span` on the call's root span for the per-turn timings. A simulated call: `get_call_execution`. `get_run_call_traces` is empty unless the agent itself sent traces for that run. You cannot hear the audio yourself: give the user the recording link (`conversation.recording.stereo` or `.mono.combined`, through `attribute_keys`) and the second to listen at, or score it in step 5. **That link can open without a sign-in**: in a report, ticket or pull request, link the call instead.

| What the caller notices | Evidence | Layer and usual fix |
| --- | --- | --- |
| Every reply is slow | Compare the four parts of a turn: endpointing, transcriber, model, voice | The largest part. Endpointing: shorten the end-of-turn wait. Model: shorter prompt, faster model, streaming. Voice: speak the first sentence before the reply is complete |
| One long silence | The tool or model call inside that gap; on Retell also `conversation.provider_log.issues` | Tool timeout. Say "one moment" before a slow tool, and set a limit |
| Agent talks over the caller | `ai_interruption_count` | Turn detection ends the caller's turn too early. Callers who pause (older people, spelling out a number) hit it first |
| Agent does not stop when cut in | `avg_stop_time_after_interruption_ms` | Barge-in, or audio that is already buffered |
| Agent stops for "mm-hm" or a cough | High `user_interruption_count` with one-word caller turns | Require more words, or a longer sound, before the agent yields |
| Wrong name, number or drug | Recording against transcript | Transcript wrong: speech-to-text (language, model, key terms). Transcript right: model. Transcript right and speech wrong: text-to-speech |
| Caller hangs up | Split by `ended_reason`, then read the last two turns | One of the rows above, or the agent never offered a person |

Slow replies and talking over callers pull against each other: a shorter end-of-turn wait makes the agent faster and makes it interrupt more. Always report both numbers.

### 5. Score the recording

Evaluators on the transcript cannot see silence, overlap, noise or a wrong pronunciation. Use one per failure you found, from [references/score-the-audio.md](references/score-the-audio.md). Scoring costs credits, so get approval. Try each on one known-bad and one known-good call first: `create_eval_config`, then `create_eval_task` with `row_type: voiceCalls`, `run_type: historical`, `sampling_rate: 100`, `spans_limit: 2` and `filters: {"trace_id": ["<bad>", "<good>"]}`. Calls older than 30 days are left out without a word unless `filters` also has a `date_range` that covers them. Read the reasons, then score more.

### 6. Reproduce it with simulated callers

Turn the failing calls into scenarios, then vary one condition at a time: background noise, accent, temper. **Not every accent on offer changes the voice**, so listen to one call before you trust an accent result. The `futureagi-simulate` skill has the build and run flow; [references/simulate-and-compare.md](references/simulate-and-compare.md) has what is special for voice.

**Before the first run, get approval for the credits, and ask where the agent's tools point.** A simulated caller reaches the live assistant, and its tools run for real: a test booking is a booking. Use staging tools, or a cloned target.

### 7. Fix one thing, then compare

**Run the baseline before anyone edits the agent on Vapi or Retell.** A run calls whatever is live there, so yesterday's version cannot be tested today. Then change one layer, bring the change in as a new version, repeat the same scenarios with the same seed and trials, and call `compare_environment_runs`. It judges each scenario by its own trials, so with one trial a changed scenario reads `inconclusive`, and an unchanged one reads `no_meaningful_change`, which proves nothing. The reference says how many calls you need.

**Comparing two versions on real calls:** first compare why callers called, the language and the hour. If one version got more of the hard calls, its total is lower although it is better on every kind. Compare inside each kind, weight both versions with the same mix, and give the interval. If the mix differs a lot, split new calls at random before you decide.

### 8. Prove it and report

- The failure from step 4 no longer happens on the scenarios that reproduced it.
- Reply delay **and** agent interruptions are no worse, and the audio evaluators agree.
- After release, run the step 3 query for equal windows before and after, with the measured counts.
- Lead with the cause, the layer and how many calls it touches. Quote the turn with its time in the call. Link the calls, the runs and the comparison. Say what was not measured.

## Gotchas

| Mistake | Fix |
| --- | --- |
| Expecting LiveKit or Pipecat calls in the Voice tab after `enable_http_attribute_mapping()` | The mapping gives no call root, so the trace exists but is not a call. Use the wrapper |
| Reading Vapi's `numUserInterrupted` as "the caller interrupted" | It counts how often the **agent** cut the caller off. Use `ai_interruption_count` |
| Comparing Retell cost with Vapi cost | `combined_cost` (Retell) is in cents, `cost_breakdown.total` (Vapi) in dollars |
| Reading a `talk_ratio` of 2 as 2% | It is agent speech divided by caller speech. In trace filters the same name is the agent's share in percent |
| Trusting `set_production_version` as a rollback of the live line | It changes what Future AGI tests. Roll the assistant back on Vapi or Retell too |
| Running right after `amend_environment_scenarios` | The edits are drafts. The run uses the saved scenarios until `save_environment_drafts` |
| Testing only web calls | They skip the phone network. Run a small phone set before release |
| Taking `Failed` from an audio check at face value | Read the reason first. "Unavailable" means that the audio could not be read |
