---
name: futureagi-epoch-auto-fix-scenarios-from-failures
description: Turn real failures into reviewed test scenarios for an environment with evidence imports (sessions, traces, calls, transcripts, dataset rows, error-feed traces, failing cases of a run), and run the Error Feed issue flow from plan to Epoch - exact request bodies, review and add steps, costs, and the traps.
---

# Scenarios from failures

Guide: https://docs.futureagi.com/docs/environments/guides/import-evidence. Issue flow: https://docs.futureagi.com/docs/error-feed/guides/run-epoch-from-an-issue-with-mcp

## Which way

| Failures come from | Use |
| --- | --- |
| One Error Feed issue, and the user wants the fix too | The issue flow below. One job: draft, review, baseline run, Epoch |
| One Error Feed issue, tests only | An `error_feed` import, never the issue flow: its drafts join the suite only by paying for a baseline run and an Epoch (`add_evidence_import_cases` answers `evidence_import_of_issue`) |
| Sessions, traces, calls, transcripts, dataset rows | An evidence import, then a run |
| A run with 3 to 11 failing cases, and the user wants stronger proof | More real failures first. If there are none, a `failing_case` import for variations they can read, then a run. These count as separate cases, unlike the variations that an Epoch writes itself, so 12 can reach "Verified". Say in the report that a held-back case may be a rewording of one the fix saw |

Aim for 12 or more cases that **fail** on the current agent, about one cause or a few related ones. Twenty copies of one conversation are one case, and a cause that only one case shows can never be held back. Leave out failures the agent could not avoid (provider outages, a dead tool).

## Evidence import

The `id` in every call is the **environment** ID (`list_harness_environments`).

### 1. Pick and import: `create_evidence_import` (no model call)

`source_kind` decides which other fields are allowed. A field of another kind is refused even at its default value, so send only what the row shows.

| `source_kind` | Body, next to `id` and `source_kind` | IDs from |
| --- | --- | --- |
| `trace`, `call` | `{"project_id": "...", "ids": ["<trace_id>"]}` | `search_traces` |
| `session` | `{"project_id": "...", "ids": ["<session_id>"]}` | `list_sessions` |
| `error_feed` | `{"project_id": "...", "picks": [{"cluster_id": "...", "source_id": "<trace_id>", "unit": "trace"}], "reproduce": false}` | `list_error_clusters`, `list_error_cluster_traces`. A server without them: copy the issue ID from its page in Error Feed, or import the same traces with `trace` |
| `failing_case` | `{"run_id": "<test_execution_id>", "scenario_keys": ["..."], "variations_per_case": 3, "reproduce": false}` | `source_scenario_key` in `list_run_calls` |
| `dataset` | `{"dataset_id": "...", "ids": ["<row_id>"], "columns": {"roles": {"<column_id>": "request", "<column_id>": "expected"}}}` | `get_dataset` |
| `transcript` | `{"transcripts": [{"name": "Refund call", "format": "text", "text": "User: ...\nAgent: ..."}], "production": true}` | the user's files, 20 at most |

- `goal` (session, trace, call, transcript): `reproduce` drafts the failure and is the default, `preserve` keeps a good conversation as a regression test, `variants` adds two variations of each.
- `reproduce: false` on the two kinds that take it: the default `true` also runs the agent on each draft when drafting ends (3 trials each for `error_feed`, 1 for `failing_case`). You pay for that run, the MCP answer does not show its result, and the baseline run measures the same thing.
- `production: true` only when the user says these are real customers.
- Transcripts leave the user's machine. Say so before you send them.

### 2. Draft: `draft_evidence_import` with `all_pending: true` (paid)

Models write the drafts in batches of 20, and each batch is billed. Say how many cases, get a yes, then poll `get_evidence_import` until `drafting` is false. A `blocked` case gives its `reason`. It stays blocked: fix the environment, then import that source again.

### 3. Review, by a person

The MCP answer has each draft's name, key and new checks, not the scenario's text. Show that list with its source conversations in one line each, and send the user to the app to read the drafts: the line "drafted scenarios waiting for your review" on the environment's **Scenarios** tab, then **Review**. Drafts of an Error Feed issue are on the issue's own page, under **Review drafts**. Ask which to keep, and check two things with them: the expected behavior is what the policy says today, and no draft tests something the agent was never asked to do.

An import can hold customer data. Don't copy its conversations into commits, pull requests or chat summaries; cite the case ID.

### 4. Add: `add_evidence_import_cases`

1. Read `list_environment_drafts`. `expected_drafts` takes the `id` and `revision` of its `environment` and `suite`. Where one is null, send `{"id": null, "revision": 0}`:

```json
{"case_ids": ["<drafted case id>"],
 "expected_drafts": {"environment": {"id": null, "revision": 0}, "suite": {"id": null, "revision": 0}},
 "idempotency_key": "<any unique text>"}
```

2. **Send all the cases you keep in one call.** A case with new checks changes the environment, and every draft left behind then answers `evidence_draft_stale`. Only cases with status `drafted` can be added. `saved: true` means the suite has them. `saved: false` means that they wait in the unsaved changes, and a run does not include them yet: somebody else's edits are there too, or the environment must be validated first (`validation_required` in `list_environment_drafts`). Show what is there (`review_environment_drafts`) before `save_environment_drafts`.
3. `draft_changed` (409): somebody edited meanwhile. Read the drafts again and retry. `evidence_draft_stale` (409): the environment changed after drafting, so import those sources again and pay for new drafts. Add first, edit the environment later.

Throw an import away with `discard_evidence_import`, after a yes. It deletes a transcript's stored text and cannot be undone; cases already added stay.

### 5. Baseline

`get_environment_run_plan` with `trials: 3` gives the price (`cost.high` ÷ 100 in dollars; `cost.available: false` means that there is no estimate). After approval, `run_environment` with a fresh `idempotency_key` and `trials: 3`, so flaky cases show. `max_credits` caps it (100 credits are $1). Then go to step 2 of the skill with its `test_execution_id`. A case that passes is not a failure to fix; it becomes a must-pass case.

## Error Feed issue flow

1. **Plan (free).** `get_issue_epoch_plan` with `project_id` and `cluster_id`.
   - `open_job_id` set: this issue already has one. Read it with `get_issue_epoch` instead of starting another.
   - `blocked.code` `environment_not_picked`: call again with the `environment_id` that tests this agent. Any other code: tell the user its message.
   - Show the user the sampled traces with their `reason`, the environment, the limits and `ship`. `fit_warnings` do not block, but they say that the environment may be the wrong one (a voice issue on a chat environment, missing tools): settle that before you pay.
2. **Draft (paid).** `start_issue_epoch` with `member_ids`: up to 20 from `sample.picks` and `sample.alternates`. All of one `unit`, and one per session. Send at least 12 when the plan has them (it samples 12 and up to 8 alternates). Three is the minimum, and drafts that pass on the current agent are no longer failures to fix. `diagnosis_override` takes the user's own words when the stored diagnosis is wrong.
3. **Review.** Poll `get_issue_epoch` until `phase` is `review`, then do step 3 above. `blocked` is an end too: no draft can run. Read each case's `reason`, fix the environment and start again.
4. **Run (paid).** Show the launch card first. `run_issue_epoch` with:
   - `case_ids`: the kept ones, at least 3, with status `drafted`, or `duplicate` when the suite already has that scenario. **Every draft you leave out is discarded for good.**
   - `surfaces`: the `id` of each entry in `defaults.surfaces` with `allowed: true`. Here they are objects; in `get_epoch_launch_options` they are plain names.
   - `locked_paths`: all of `defaults.locked_paths`, or it is refused.
   - `budget_credits`: dollars × 100. It caps the Epoch only; the baseline run comes on top. That run tries each case once, so a flaky draft can count as a failure.
5. **Follow.** `phase` goes `measuring`, then `launched`; from there use `get_epoch` with `epoch.id`. `ended` with an `ending` means no Epoch started, most often because too few kept cases failed on the current agent. That is news: the issue may already be fixed. Check its latest traces.

An environment holds at most 36 scenarios from issues by default (`issue_scenarios` in the plan). At the limit, the user removes older ones on the **Scenarios** tab.

An issue-flow ID is not an Epoch ID. Before `launched`, stop with `stop_issue_epoch`; after, with `stop_epoch`. Scenarios already added stay in the suite.
