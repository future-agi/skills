---
name: futureagi-skills-loads-and-usage
description: Load a library skill in an application so that every load is recorded, see which agents run which version, explain "no loads", find stale and unused skills safely, and answer which reference files agents read.
---

# Loads, versions in use, and stale skills

## Load a skill in an application

Load by label, not by number, or a release and a rollback never reach the app. A coding agent takes the skill from its folder instead: see [repository-and-ci.md](repository-and-ci.md).

**With the read-only key** (a preview; a workspace admin makes it on the skill's **Install** tab). It can read only this skill, and the SDK checks every file against its digest. Needs `futureagi` 0.8.0 or `@future-agi/sdk` 0.3.0, and `fi-instrumentation-otel`.

```python
import os
from fi.platform import Client, ContextAuth
from fi.skills import SkillsClient
from fi.telemetry import agent_scope, declare_skill
from fi_instrumentation import register
from fi_instrumentation.fi_types import ProjectType

tracer = register(project_name="support-bot", project_type=ProjectType.OBSERVE).get_tracer("app")
client = Client(auth=ContextAuth(os.environ["FI_CONTEXT_CREDENTIAL"]), base_url=os.environ["FI_CONTEXT_ORIGIN"],
                workspace_id=os.environ["FI_CONTEXT_WORKSPACE_ID"])
skill = SkillsClient(client).resolve("refund-policy", label="production")
instructions = skill.read_file("SKILL.md")                      # at start: outside a span, so this records nothing

def answer(question):
    with tracer.start_as_current_span("request"), agent_scope(agent="refund-agent"):
        declare_skill(skill)                                    # records the load for this request
        ...                                                     # the model call, with `instructions`
```

Three things end in "no loads", without an error:

- **The read is not inside a recording span.** An app that reads the skill once at start never records a load. Read it inside the request, or call `declare_skill(skill)` in every request as above.
- **The span comes from the wrong tracer.** `register()` does not make its provider global, so `trace.get_tracer(...)` gives spans that record nothing. Take the tracer from the provider, or pass `set_global_tracer_provider=True`.
- **The project has the wrong type.** The default of `register()` is an experiment project. Loads are read from Observe projects only.

In TypeScript the names are `declareSkill` and `withAgentScope` from `@future-agi/sdk/telemetry`.

Read the label again from time to time (for example every 5 minutes), and keep the last good copy when that fails. The resolution expires after 15 minutes, so resolve again instead of keeping `skill` for later reads. The key itself expires after at most 90 days: put the date in the calendar, or the app runs on its last copy without a word. To check the setup, print `fi.telemetry.status()` **inside the app**: `provider` must not be `none`. The command `python -m fi.telemetry doctor` looks only at its own process, so it reports `none` for every app.

**With the ordinary API key** (when the read-only key answers `503 skills_unavailable`): `SkillsClient` refuses it with 401. Use the management call, and send the span yourself with the same `tracer`:

```python
from fi import Client

skill = Client().skills.resolve(name="refund-policy", label="production", include_content=True)
files = {file.path: file.content for file in skill.files}

def record_load(agent):                                         # call it inside the span of each request
    tracer.start_span("skill.load", attributes={
        "fi.skill.id": str(skill.skill_id), "fi.skill.name": skill.name, "fi.skill.version": skill.version,
        "fi.skill.version_id": str(skill.version_id), "fi.skill.digest": skill.digest,
        "fi.skill.requested_label": "production", "fi.skill.load.via": "explicit",
        "fi.skill.load.evidence": "delivered", "gen_ai.agent.name": agent}).end()
```

This call does not tell the server that you record, so `diagnosis` keeps saying `partially_recording` (or `sdk_cannot_record` before the first load) although your loads are complete: read the rows. A load counts only when ID, version ID and digest all match a published version. Others land in `mismatch`. The same span works from any language, and for a skill that an agent reads over MCP. All attributes: https://docs.futureagi.com/docs/skills/guides/skill-loads-in-traces

## Which agents load which version

`get_skill_usage` with `resource_id`, `from`, `to` (UTC, at most 30 days, `to` from `date -u`), `group_by: "agent"`, `limit: 10`. In each row:

| Field | Reads as |
| --- | --- |
| `agent.name`, `version`, `traces`, `last_seen` | who, what, how much, when last |
| `requested_labels: {"production": 40}` | follows the label: a release reaches it |
| `requested_versions: {"6": 40}` | pinned to 6: no release and no rollback reaches it |
| `failed_requests`, `latency_ms`, `cost` | about the whole trace, not about the skill. Do not compare below 30 traces (`low_sample`) |

Rows overlap (one trace can load several skills), so never add them up. "Version 7 fails more than 6" can be the traffic: compare the same agent, or use the platform's own before-and-after verdict, `runtime.move.verdict` with `group_by: "skill"`. It is about the last move of `production` only, compares 24 hours on each side, needs an agent with 30 traces on both, and is gone 8 days after the move. Start the window at least a day before the move, or it says `not_enough_data` or `null`.

Read `diagnosis.state` before you say "all agents have it" or "nobody uses it":

| State | Meaning |
| --- | --- |
| `never_fetched`, `not_fetched_in_window` | nobody downloaded it. The only states that point to "unused" |
| `non_sdk_fetches`, `sdk_cannot_record` | it is downloaded over MCP or REST, or by an old SDK. Use is unknown |
| `tracing_unavailable` | `FI_SKILLS_TRACING=off`, or no tracer when the app read the skill |
| `partially_recording` | there are loads, but some clients that fetch the skill cannot report them. `diagnosis.consumers` gives channel and SDK version of each, never a name (`label` is empty); the table is not the whole picture |
| `awaiting_loads` | the app could report and did not. Check the three points above first |
| `no_tracing_project`, `no_readable_projects` | no traces, or no access to them |

**Why does an agent still have the old version?** REST `GET /model-hub/skills/comparison/?resource_id=...&label=production&window=7d` looks at the last move of that label (any label) and gives a `verdict` and, in `adoption`, one row per agent. **`window` (`1h` to `7d`, default `24h`) counts forward from the move, not back from now**: with `24h`, an agent that changed two days after the move still shows the old version. For a move older than 7 days use `get_skill_usage` with a recent `from`.

| `not_moved_reason` | Meaning |
| --- | --- |
| `got_new` | it has the new version |
| `asked_for_version` | the app pins a number |
| `pinned_in_context`, `waiting_for_context_release` | an agent context holds the old version; the second one follows the label and only needs a new release of the context |
| `got_old_after_move` | it read the old text after the move; with `cached: true` it kept an old copy |
| `not_seen` | no load since the move: wait, or ask for traffic |

For clients that cannot report loads, REST (with the key of a person; a system key gets 403) shows which version each key downloaded since `production` moved: `GET /model-hub/skills/{id}/adoption/`. `GET /model-hub/skills/{id}/usage/?days=90` has the consumers by name and channel. `GET /model-hub/skills/{id}/labels/history/` says who moved a label, when, and with which note; no MCP tool does. For a move with an API key it names the key, not the person.

- **Which version did this trace use?** `get_trace`, then the span `skill.load`: `fi.skill.version` and `fi.skill.requested_label`. No such span means not recorded, not "no skill".
- **Did anybody move a label today?** A move puts the skill at the top of `list_skills` (sorted by `updated`), and so does a publish. Read `markers` with `projection: "series"` for each skill updated since then.
- **Is a context behind production?** For each entry of `descriptor.links` compare `version` with the version under `production` in `list_skills`. The entry stays on that version until the context is released again, also when `requested` is a label. A system key gets 403 on contexts.

## Stale and unused skills

1. `list_skills`, all pages, **before you open any skill** (your own reads raise `fetches_7d`).
2. `get_skill_usage` with `group_by: "skill"` over 30 days, all pages (`limit: 10`). It has a row for every skill, also with 0 loads. Read `traces` and `runtime.can_record`.
3. Sort each skill into one group:

| Group | Sign | Next step |
| --- | --- | --- |
| Half published | no `production` in `labels` | Loading without a label fails with 404. Release it or archive it |
| Release forgotten | `production` is behind `latest_version` for more than two weeks | Read the notes of the versions between. Test and promote, or say why not |
| Worse since the last release | `list_skills` with `regressed_after_last_label_move: true` **and `label: "production"`** | Look at the traces, then roll back |
| In use | `traces` above 0 | Leave it |
| Unknown | 0 traces, `can_record` false, `fetches_7d` above 0 | Ask the consumer. Do not archive |
| Probably unused | 0 traces, no fetch in 90 days (REST `usage/?days=90`), `used_by` 0, and `GET /model-hub/skills/{id}/context-dependents/` is empty | Show the list with owner and last change, and let the owner archive it |

**Without `label`, the filter `regressed_after_last_label_move` judges the last move of any label.** One move of `review` after the release, and a broken production release is missing from the answer.

**`no_runtime_load_days` is not the list of unused skills.** It returns only skills that an app downloaded with an SDK that can report loads. A skill that nobody ever downloaded is **missing** from it, and so is one that is read over MCP.

A copy in a repository or on a laptop makes no fetch. Search the team's repositories for `.futureagi-skills.lock.json` and for the skill name before you call a skill dead.

## Which files are never read

`get_skill_usage` with `resource_id` and `group_by: "file"`. Look at `summary.files_read.loads_with_evidence` first. **If it is 0, you cannot answer from here**: the client did not report files, and the Python SDK 0.9.0 and TypeScript SDK 0.4.0 never do. An empty table is then no proof that a file is dead weight.

Answer it from traces instead: find the tool span with which the agent reads files (`list_trace_properties`, then `search_traces` or `run_sql`), and count the file path over at least 30 traces that loaded the skill. Before you remove a file, check that `SKILL.md` says when to open it. A file that is never read is often one that is never mentioned.
