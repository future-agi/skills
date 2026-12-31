---
name: futureagi-voice-simulate-and-compare
description: What is special about simulating phone callers on Future AGI - live tools, accents, background noise, interruptions, web versus phone - and how to compare two versions of a voice agent so that the verdict holds.
---

# Simulated callers and version comparison

The build and run flow (preflight, build, drafts, run, results) is in the `futureagi-simulate` skill. This page holds what changes for voice. Builds, drafts, validations, version checks and runs cost credits: get approval, and set `max_credits` on `run_environment` (100 credits are $1).

## Before the first run

- **Tools are live.** Connected by ID, the agent's tools run wherever they point. Ask for staging tools, or test a cloned target: https://docs.futureagi.com/docs/environments/guides/provider-import
- **Build from the registered agent**, not from its raw ID: `get_build_preflight`, then `create_environment_build` with the agent-version body. Set the artifact level to `full`, or there is no recording to score.
- **Web or phone.** A web call skips the phone network. Use it for daily work, and run a small phone set before a release. On Retell web calls the simulated caller always speaks first.
- **LiveKit and phone-number agents** cannot be read. The system prompt you give only seeds the scenarios. Keep it equal to the live one.
- **A LiveKit or phone agent that traces itself sends test calls to its production project, without a mark.** Test a second worker with its own project, or mark the call: see the tracing reference.
- **Outbound**: a scenario can play a callback or a mailbox, but no real outbound dial is tested: https://docs.futureagi.com/docs/environments/guides/outbound-voice

## Make callers who find the failure

Start from real calls: `create_evidence_import` with `source_kind: "call"`, the project and the trace IDs, then `draft_evidence_import`. Then change one condition at a time with `amend_environment_scenarios`:

```json
{"id": "<environment>", "changes": [
  {"op": "set_field", "scenario": "reschedule_visit", "field": "background_noise", "value": "street"},
  {"op": "set_persona", "scenario": "reschedule_visit", "persona": {"accent": "Indian", "languages": ["English"]}}]}
```

The edit is a draft, and a run keeps using the saved scenarios until you call `review_environment_drafts`, `validate_environment_drafts` and `save_environment_drafts`. `list_environment_drafts` gives the revisions and candidates that these need. Read the receipt of each change: a refused one does not raise an error.

| Condition | How | Watch out |
| --- | --- | --- |
| Background noise | `background_noise`: `street`, `vehicle`, `transit`, `airport`, `retail`, `office`, `home`, `hospital`, `outdoors`, `crowd`, or `false` for a quiet line | Keep the same scenario on a quiet line as the control |
| Accent | `persona.accent` | See below. For a caller who speaks another language, set `languages` and leave the accent |
| Angry, fast, loud | `persona.personality`: `Impatient and direct` or `Emotional` | |
| Other traits | `languages`, `communication_style`, `occupation`, `location` | `scenario_editing` in `list_harness_scenarios` lists the accepted values |
| Interruptions | Cannot be requested for one scenario | See below |

**Three of the five scenario accents can sound American.** The accent only picks a voice (agent-learning-kit 0.3.9 with its default Cartesia voices). `Canadian` and `Neutral` get the same voices as `American` at every age. `Australian` does too for ages 32 to 50. `Indian` is different, except for men from 50 up. So a pass "with a Canadian accent" tested nothing new. For more accents (Spanish, Mandarin, Tamil, German and about 40 others), let the user create a voice persona in the app and pass it as `persona_id` to `run_environment`: it then speaks in every call of that run. Below age 50 these get a voice of their own (`Southern` only below 32); from 50 up most fall back to an American one. Compare with an `American` run, and listen to one recording of each. A scenario drafted from a real call is still spoken by a simulator voice.

**Interruptions are drawn by chance.** By default about 4 in 10 calls get a short interjection while the agent speaks, and each run draws again, even with the same `seed`. So run more trials, and judge interruption handling only on calls that had one: `avg_stop_time_after_interruption` is not null in `list_run_calls`.

**The docs differ here** (checked December 2026). The Personas page offers conversation speed, interrupt sensitivity, finished-speaking sensitivity and background noise on a saved persona. A run started with `persona_id` does not send any of these four to the caller, and gives no warning. Who the person is and how they talk (age, personality, style, accent, language) is sent. Set noise on the scenario.

## Read a voice run

`list_run_calls` with `group_by: "accent"` shows which callers fail. The group is the label in the scenario, not proof of what was heard. For each call it gives `latency_ms` (here it **is** the reply delay), `avg_stop_time_after_interruption`, `ai_interruption_count` and `background_noise`. A `null` was not measured; 0 is a measured zero. An errored call says nothing about the agent: leave it out and say how many there were.

## Compare two versions fairly

1. **Baseline first.** A run of a Vapi or Retell agent calls the live assistant, so an old version cannot be tested after the edit. If it was edited already, restore the old settings at the provider, or duplicate the assistant and connect the copy.
2. **Bring the change in.** Vapi or Retell: edit at the provider, then `change_agent_version` with `kind: "sync"`. LiveKit or phone: `kind: "manual"` with the new prompt. Code: `sync` or `upload`. If an environment owns the agent (`managed_by_environment`), `sync` and `upload` still work, but the environment must be rebuilt on the new version, and a prompt change goes through `create_environment_agent_version`. Poll `get_agent_version` until its check has passed. A Retell agent with a custom LLM cannot be synced.
3. **Check that they are comparable**: `check_agent_version_compatibility`. `clean` means that only prompt, model or voice moved. For new or removed tools, rebuild first.
4. **Repeat the same test.** `get_environment_run_plan`, then `run_environment` with the new `agent_version_id` and the same `environment_version_id`, `suite_version_id`, `scenario_ids`, `seed` and `trials`, and a fresh `idempotency_key`. The baseline's seed is `execution.seed` in `list_run_calls`; send it as text.
5. **Compare**: `compare_environment_runs` with `runs: "<baseline>,<new>"`, the baseline first. Repeat with `group_by: "accent"`.
6. **Decide on three things together**: the pass rate, the reply delay, and how often the agent cut in.

**The tool judges each scenario by its own trials. For the whole run it gives only the two pass rates**, so judge those yourself. The platform's rule is a difference above 10 points with a 95% interval (Newcombe) that excludes zero:

| Compared | What it takes |
| --- | --- |
| One scenario | A flip on one trial is `inconclusive`. Three trials settle only 0 of 3 against 3 of 3; five also settle 2 of 5 against 5 of 5 |
| Whole run, 60% to 90% seen | about 20 calls for each version |
| Whole run, 70% to 90% seen | about 40 |
| Whole run, 80% to 90% seen | never: 10 points is not above the limit |

These are the smallest numbers that settle exactly the rates you saw, so plan for more. Add different scenarios before you add trials: ten trials of one caller are not ten callers. Read `inconclusive` as "not known", never as "no change". Equal pass rates always read `no_meaningful_change`, even 1 of 1 against 1 of 1, so count the trials before you repeat that verdict.

7. **Promote after approval.** `set_production_version` changes which version Future AGI tests. The live line changes only at the provider or in your deployment.
