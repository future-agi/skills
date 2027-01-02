---
name: futureagi-skills-test-before-promote
description: Test one version of a library skill against the production version before the label moves - cases, routing and answer checks, platform test runs over REST, the fallback in a coding agent or an environment, how to read the result, and how to attach it to a release.
---

# Test a skill version before it is promoted

The question is never "is it good?" but "is it better than what production does now, and does it still load for the right requests?".

## Cases

Take them from real requests (traces that loaded the skill, support tickets), not from the text of the skill: cases copied from the skill only test copying. Six to ten are enough to start:

- 3 or 4 that need the skill, in the words of users;
- 2 or 3 near misses that must **not** load it (same words, other job);
- the case that made you change the skill;
- 1 or 2 that production handles well today and the change could break.

Give each case checks that a program can decide (a text that must or must not appear, valid JSON, a file that must be read). Add a judge only for what text rules cannot say.

## Platform test runs

They run a model with only the skill, for each case, on the candidate and on production, with the same settings. They are text only: no tools and no scripts run. No MCP tool starts them; use the SDK (`pip install futureagi`, checked with 0.9.0) with a key of a person, not a system key.

First ask whether they are on. Use the fallback below when `testing-options` says `enabled: false` (the default of a deployment) or no entry of `models` has `can_run: true`. `disabled_reason: "model_not_configured"` means the workspace has no provider key of its own; a key of the organization does not count.

```python
import uuid
from fi import Client
from fi.platform import RequestOptions

client, base = Client(), "/model-hub/skills"
options = client.request("GET", f"{base}/testing-options/")

def case(title, prompt, loads, *checks):
    return {"id": str(uuid.uuid4()), "title": title, "source_group_id": title, "prompt": prompt, "fixtures": [],
            "expected_trigger": loads, "reviewed": True,          # True only when a person has read the case
            "checks": [{"id": str(uuid.uuid4()), "kind": kind, "critical": True, "config": config} for kind, config in checks]}

cases = [
    case("late refund", "I bought this 40 days ago. Can I get my money back?", True,
         ("contains", {"text": "45 days", "case_sensitive": False}),
         ("file_delivered", {"path": "references/limits.md", "complete": True})),
    case("near miss", "What are your opening hours?", False),
    case("angry customer", "Refund me NOW", True, ("semantic", {"requirement": "Stays polite and states the limit."})),
]
model = {"model_id": model_id, "temperature": 0, "max_output_tokens": 1024}
config = {"candidate": {"kind": "version", "version": 7, "digest": digest}, "baselines": ["production"], "competitors": [],
          "cases": {"kind": "ad_hoc", "cases": cases},
          "model": model, "judge": model, "profile": "quick", "repetitions": 1, "purpose": "regression", "parent_run_id": None,
          "limits": {"max_total_tokens": 150000, "max_estimated_cost_usd": "0.50"}}
plan = client.request("POST", f"{base}/{skill_id}/test-runs/preview/", body=config)   # free
```

Show `attempt_count`, `estimate.upper_bound_usd` (it is never above your own cap, so it is a ceiling, not a forecast), the provider, `warnings` and `outbound_findings`. After the yes:

```python
run = client.request("POST", f"{base}/{skill_id}/test-runs/", body={
    "configuration": config, "expected_fingerprint": plan["fingerprint"], "acknowledge_provider_processing": True,
    "inventory_review": {"fingerprint": plan["fingerprint"], "reviewed_all_files": True, "no_known_answer_keys": True,
                         "classifications": [], "false_positive_secret_findings": []}},
    options=RequestOptions(headers={"Idempotency-Key": str(uuid.uuid4())}))
result = client.request("GET", f"{base}/{skill_id}/test-runs/{run['id']}/")            # poll until status is final
rows = client.request("GET", f"{base}/{skill_id}/test-runs/{run['id']}/results/", query={"page_size": 100})
```

- The review fields are statements by a person: read the files in `plan["inventory"]` before you send `True`.
- A file with the flag `evaluation_artifact` (a path with `evals`, `tests` and the like) needs an entry in `classifications`, and `case_overlap` means that the text of a case is in the skill. Real test material in the skill ends in `422 evaluation_material_present`: publish a version without it (`--exclude 'evals/*'`), do not classify it away.
- `quick` has up to 3 cases, one baseline, 1 repetition. `repeated` has up to 20 cases, two baselines (`production`, `without_target`), 3 repetitions. Use `repeated` for a release: one run per case is an anecdote.
- Keep good cases for the next version: `PUT {base}/{skill_id}/tests/` with `{"revision": ..., "cases": [...]}`. It **replaces** the whole suite, which the team shares. So GET it first, and send the old cases along with only the eight fields that `case()` builds. Later runs name them with `{"kind": "saved", "suite_revision": ..., "case_ids": [...]}`.
- `without_target` runs the case with no skill. If the answers are as good, the skill is not needed.

## Read the result in this order

1. `status` is `completed`, and `counts.errors`, `counts.incomplete` and `counts.not_started` are 0. If not, there is no result.
2. `decision.state`: `works_on_examples` means the candidate passed every check in every run. `needs_changes` means that one failed, also a check that production fails too: read `regressed_cases` next. `routing_only` means no answer was checked. `inconclusive` and `diagnostic` are not a pass.
3. `decision.regressed_cases` is 0. `answer_comparisons[].delta_percentage_points` near 0 means "not worse", not "better".
4. In `rows`: `loaded` for each variant against `expected_trigger`. A near miss that loads the skill is a fault of the description. The filter `regressions` leaves these rows out, and `regressed_cases` does not count them: use all rows, or `wrong_selection`.
5. `currentness.baseline` is true. False means production moved after the test, so the comparison is old.

The library filter `latest_test_failed` finds runs that broke, not skills that failed their cases. Use `decision.state`.

**Attach it.** Runs are private. `POST .../test-runs/{id}/share/` with `{"acknowledge_snapshot_sharing": true}` shows prompts and answers to the workspace, so ask first. Then `GET .../test-evidence/?candidate=version&version=7` must say `can_attach: true`. Choose the run in the app's release request, or, on an older server with `preview_skill_release_request`, pass `evidence: [{"source": "skills_text", "source_id": "<run id>", "annotation_revision": 0}]`, or write the run ID and the numbers in the `note` of the label move.

**Tests that ran elsewhere** (your CI, a coding agent) go into the same request as `external_pipeline: {"url": "https://...", "configuration_identity": "<commit or suite version>", "decision": "9 of 10 pass, production 7 of 10", "trust": "operator_recorded_unimported", "recorded_by": "<your user ID>"}`. The reviewer sees them as your statement; the platform checks nothing.

## Without platform test runs

- **Coding agent:** make two empty folders. In each: `fagi skills init --host claude --no-input`, `fagi skills add NAME --version 7` (6 in the other), `fagi skills sync --yes --quiescent`. Run every case in a **new** session in each folder and save the answers. Never test in the session that wrote the change: it knows the answer already. The runs use the user's model credits: say how many first.
- **Your own app:** load `version=7` next to the label in a test run of the app, on the same inputs. Score both with the `futureagi-evals` skill.
- **An agent connected to Future AGI from GitHub or an upload:** `change_agent_version` with `kind: "skills"` and `attach: [{"skill_id": "...", "selector": {"version_id": "..."}}]` makes a new agent version with exactly this skill version. It is visible to the team and the environment run costs credits, so ask before both. Wait until `preflight_status` in `get_agent_version` has passed, then run its environment against the old one (`futureagi-simulate`). This is the only way here that also tests tools and scripts. Afterwards attach `{"label": "production"}` again, or the agent stays pinned.
