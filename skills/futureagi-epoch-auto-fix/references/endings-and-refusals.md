---
name: futureagi-epoch-auto-fix-endings-and-refusals
description: What each Epoch state, failed check and refusal code means and the next action, how to stop, retry or continue an Epoch, and the fagi CLI and Python SDK calls that do the same as the MCP tools.
---

# Endings and refusals

Guide: https://docs.futureagi.com/docs/environments/guides/review-an-epoch

## Endings (`state` in `get_epoch`)

| `state` | Meaning | Next |
| --- | --- | --- |
| `ready` | A candidate passed every check that could be measured | Read the verdict, then ship |
| `no_improvement` | No candidate passed | The table below |
| `not_reproduced` | The cases passed when they were run again | Run with `trials: 3`. If they still pass, the failure was chance or is already fixed |
| `too_few_cases` | Too few of the written variations failed | Import more real failures, or a `failing_case` import |
| `out_of_budget`, `out_of_time` | Paused with its work saved. It may already hold a winner that can ship | `continuable: true`: the user raises the budget or adds time on its page in the app; no MCP tool does it. Don't start a new Epoch, which pays for the same checks again |
| `stopped` | Someone stopped it | It cannot be retried or continued. Launch again when wanted |
| `failed` | It could not finish; `failure` says why | `retryable: true`: `retry_epoch`, once and after a yes: finished check runs are reused, the rest spends up to the same budget. An attempt of your own is never retryable; submit it again |

`queued`, `running` and `stopping` are not endings. In `queued`, `queue.reason` says whether your organization's limit or the platform is the wait.

## No candidate passed

Look at the check that stopped **most** candidates:

| Stopped at | Usual cause | Change before the next launch |
| --- | --- | --- |
| `target` | The cause is outside what it may change (code, a tool, missing knowledge), or the cases have several causes | Compare `diagnosis.causes` with the allowed surfaces. Allow `code` in the agent's Constraints, or split the cases by cause |
| `held-back` | The fix fitted only the cases it saw | More varied failing cases. Cases that an Epoch searched on are never held back later, so new proof needs new failures |
| `must-pass` | Two tests want opposite things, or the rule is too wide | Read the broken cases. If a test is out of date, archive it and run again |
| `repeats` | Works only sometimes | Often needs a check in code rather than a sentence in the prompt |
| `ceilings` | Slower or dearer than allowed | Ask the user whether a wider margin is acceptable |

## Refused before the start

`blocked` in the launch options carries most of these codes. Those marked (launch) come only when you launch, while `blocked` is still null.

| Code | Do this |
| --- | --- |
| `fix_source_running` | Wait for the run to finish |
| `fix_run_active`, `issue_epoch_measuring` | Another Epoch holds this environment; one runs at a time. Read it with `list_epochs` |
| `fix_agent_not_editable` | A hosted or phone agent. Change it at its provider, then **Verify a change** in the app |
| `fix_targets_too_few` (launch) | Fewer than 3 failing cases. Import more, or fix it yourself: an attempt has no minimum |
| `fix_source_eval_only_failures` | Only evals failed, no sub-goal. Sharpen the scenarios' sub-goals and run again |
| `fix_source_errored`, `fix_source_unjudged` | The run broke or was not graded. Repair that first |
| `fix_source_unverified_checks`, `fix_scenarios_unverified` (launch) | The scenarios' own checks were never proven to work. The user validates them in the app, then run again |
| `fix_targets_held_back`, `fix_targets_all_test` (launch) | An earlier Epoch, or the test split of a locked version, holds back every one of these cases, so there is nothing left to learn from. Import new failures |
| `fix_variations_source_moved`, `fix_draft_open` (in `variations_blocked`) | The environment changed since the run, or holds unsaved changes. Save or discard them, run again, launch from the new run |
| `epoch_wider_than_agent` (launch) | You asked for a surface, model or file the agent's Constraints forbid. Narrow the request, or the user changes the Constraints |
| `fix_models_exclude_source` (launch) | Your `allowed_models` left out a model the run used. Leave the field out |
| `usage_limit`, `fix_org_spend_cap_exceeded`, `fix_org_monthly_quota_exceeded` | Money or plan. Show the user `quotas` |
| `fix_org_queue_limit_exceeded`, `fix_start_rate_limited` | Too many Epochs of your organization wait, or started this hour. Try again later. The first message also offers to stop a queued one: only when the user names it, because it can be a teammate's and a stop is final |

`variations_blocked` counts only when fewer than 12 cases fail. With 12 or more, ignore it.

## Refused when shipping

| Code | Do this |
| --- | --- |
| `fix_base_moved` | The agent's branch or the environment's default version changed since. Use the patch. When the default changed, the Epoch's page also offers **Re-check the change** (paid), which proves the patch on the new version, but not for an Epoch that wrote variations |
| `fix_grading_pending` | Evals still score the winner. Wait |
| `fix_github_use_pull_request` | A GitHub agent cannot be made default here. Open the pull request |
| `fix_github_not_connected`, `github_installation_not_connected` | GitHub is not connected through the Future AGI app. The user connects it, or takes the patch |
| `fix_candidate_not_proven`, `fix_override_needs_person` | The checks did not pass. Only a person in the app may decide |
| `fix_github_no_write_access` | The repository's owner approves the Future AGI GitHub App's request for write access to contents and pull requests |
| `fix_patch_too_large` | Too big for an MCP answer. **Download patch** on the Epoch's page. An older server cuts the middle out instead, and `git apply --check` fails |
| `fix_run_closed` | Someone marked the Epoch superseded or dismissed. Ask before a person reopens it |

## Stop

- Running Epoch: `stop_epoch`. Final, keeps the current agent. The cases it searched on can't be held back by a later Epoch.
- Issue flow before `launched`: `stop_issue_epoch`. The drafts are dropped or the baseline run is canceled.
- "Kill it" is approval enough. If two are running, ask which. Then report `spent_credits` ÷ 100 in dollars.

## Without MCP

The CLI (`npm install -g @future-agi/cli`, checked with 0.3.1) and the Python SDK (`futureagi` 0.9.0 or later) call the same API and count 100 credits to $1. The `fagi epoch` and `fagi api epoch` launch and retry commands start at once, with no question: use `--dry-run` first where it exists.

| MCP | CLI |
| --- | --- |
| `get_epoch_launch_options` | `fagi api epoch launch-options get --source-run-id ID --json` |
| `launch_epoch` with every default | `fagi epoch run ID --dry-run`, then without it. Only when `defaults.locked_paths` is empty: 0.3.1 sends no locked paths, and the platform refuses that (`epoch_wider_than_agent`) |
| `launch_epoch` with your own cap or locked paths | `fagi api epoch launch --source-run-id ID --target-scenario-keys A,B --surfaces prompt,tools --budget-credits 1500` |
| `get_epoch`, `stop_epoch`, `retry_epoch` | `fagi epoch status ID --json`, `fagi epoch stop ID`, `fagi epoch retry ID` |
| `open_epoch_candidate_pull_request` | `fagi api epoch candidates pull-request open --id ID --candidate-id CID` |
| the patch, the issue flow | Not in the CLI. Use the SDK |

`fagi api epoch launch` fills nothing in: add `--protected-scenario-keys` and `--locked-paths` from the launch options. In Python:

```python
from fi import Client

epochs = Client().simulation.epochs
opts = epochs.launch_options(source_run_id=run_id)
if opts.blocked:
    raise SystemExit(opts.blocked.message)
epoch = epochs.launch(
    source_run_id=run_id,
    target_scenario_keys=opts.suggested.target_scenario_keys,
    protected_scenario_keys=opts.suggested.protected_scenario_keys,
    surfaces=opts.defaults.surfaces,
    locked_paths=opts.defaults.locked_paths,
    budget_credits=1500,  # $15
)
```

The docs' SDK quickstart launches with one scenario and the `code` surface. Both are refused on a default agent: it takes 3 failing cases, and code is off. The held-back pass rate is null here and in the CLI too. `epochs.candidates.patch(epoch_id, candidate_id)` returns the patch as text, and `client.simulation.issue_epochs` has `plan`, `start`, `get`, `run` and `stop`.
