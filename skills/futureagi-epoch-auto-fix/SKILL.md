---
name: futureagi-epoch-auto-fix
description: Let Future AGI fix an agent by itself (an Epoch), or check your own patch on its failing cases. Use when the platform should try a fix, for a candidate, winner or refused fix, what a run did or costs, or to turn real sessions or issues into test scenarios.
---

# Future AGI Epoch

An Epoch takes failing test cases of an agent, tries changes (or checks yours), and proves the best one on cases the fix never saw. Your job ends in one of two ways: a change that passed the checks and is shipped with its verdict, or a plain reason why nothing safe was found. The agent changes only when the user ships.

**Another job?** Load that skill instead, if it is installed - a fix that you and the user work out step by step: `futureagi-agent-improvement`; only the reason for a failure: `futureagi-investigate`; a simulation without a fix: `futureagi-simulate`.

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

- making scenarios from traces, sessions, calls, transcripts, dataset rows or earlier failing cases, and the whole Error Feed issue flow: [references/scenarios-from-failures.md](references/scenarios-from-failures.md)
- writing the fix yourself: the brief, submitting over MCP or the `fagi` CLI, reading the attempt's verdict, trying again: [references/coding-agent-attempt.md](references/coding-agent-attempt.md)
- what every ending, check and refusal means and what to do next, plus stop, retry, CLI and SDK equivalents: [references/endings-and-refusals.md](references/endings-and-refusals.md)
- credentials, MCP/SDK/REST access, packages, docs access: [references/platform.md](references/platform.md)

## Know these first

- **Credits come in two sizes.** In these MCP tools, the REST API, the CLI and the SDK, 100 credits are $1. The wallet, the pricing pages and the newer app's Epoch pages count 1 credit as $1, and so does a REST request with the app's own header `X-FI-Credit-Unit: usd_1`: don't send it. So "at most 40 credits" can mean 40 cents or $40. Ask which, **even when the user already approved the launch**, and send dollars × 100.
- **The run's ID is its test execution ID**: `test_execution_id` in tool answers, the last part of the run page's address. A job ID or an environment ID answers Not found. Find runs with `list_agent_runs` or `list_test_executions`.
- **Tools.** If a tool is not in your list, find it with `search_tools`. If the Epoch tools are missing or answer `Tool is disabled`, the plan has no Epoch, the **Epoch** tool group is off (**Settings > MCP Server**), or the sign-in is older than the group and has to be made again. Say which tools are missing, and offer the manual loop in the `futureagi-agent-improvement` skill.
- **You see less than the user does.** Only a person signed in to the app reads the held-back cases and their pass rates. For you, the CLI and the SDK they are left out or null, without a note. Say that they are hidden; never report them as missing or as zero.
- **Never send `override_reason`.** Only a person in the app can ship a change the checks refused. When the user says "force it", give them the Epoch's page and the check that failed.

## 1. Find the starting point

Look first for work someone already paid for. These reads are free.

| The user has | Look first | Then |
| --- | --- | --- |
| An Error Feed issue | `list_issue_epochs`, then `open_job_id` in `get_issue_epoch_plan` | The issue flow in [references/scenarios-from-failures.md](references/scenarios-from-failures.md). It drafts, runs the baseline and launches; use the card in step 4 before each paid call |
| Traces, sessions, calls, transcripts, dataset rows | `list_evidence_imports` of the environment | Import them (same reference), run the environment, go to step 2 |
| A finished run with failures | `list_epochs` with `environment_id` | Step 2 |
| A fix already written | `attempts` in `get_epoch_coding_agent_brief` | [references/coding-agent-attempt.md](references/coding-agent-attempt.md) |
| An Epoch that ended | `get_epoch` | Step 5 |

Epoch changes only agents connected from GitHub or uploaded as code. For a Vapi, Retell, LiveKit or phone agent, use `get_debug_failures` for the causes, let the user change the agent at its provider, and point them to **Verify a change** in the app, which runs the held-back and must-pass checks on the new version. With no environment yet, start with the `futureagi-simulate` skill.

## 2. Check that the failures are worth paying for

1. Call `get_epoch_launch_options` with `source_run_id` (free). If `blocked` is set, act on its message; the endings reference lists the codes. `blocked: null` does not promise a start: it says nothing about too few cases, and under 12 failing cases `variations_blocked` counts too.
2. Open 3 to 5 failing calls of scenarios in `suggested.target_scenario_keys` (`list_run_calls`, then `get_call_execution`) and sort them: the agent is wrong, the **test** is wrong, or the setup broke (a tool's 401, a timeout). One wrong test can reject every good fix. If you see all the failing cases (step 3) and 3 or more stay, leave its key out of the launch: free. Otherwise, with the user's yes, take it out with `archive_environment_scenario`, run again (paid), and start from the new run. Broken setup is not for Epoch. If you will write the fix yourself and the user wants proof on unseen cases, read step 1 of the coding-agent reference **before** you open any call: what you have read cannot be held back from you.
3. Count the failing cases, because the number decides how strong the proof can be. **The launch options hide the held-back cases from you**: a run with 14 failing cases shows 10. The total is `failed` + `flaky` in `result_counts` of `list_run_calls` with `rows: "scenarios"`, less those that failed only on evals. Don't name or hunt for the missing cases.

| Failing cases | What an Epoch does | Strength to expect |
| --- | --- | --- |
| 1 or 2 | Refuses to start | Fix it yourself (step 3): your own attempt takes even one failing case. Or import more |
| 3 to 11 | Writes 3 to 6 variations of each, keeps those that also fail, and ends if fewer than 12 cases result | Limited validation. A case and its variations are held back together, so one in three is rarely the 4 different cases that "Verified" needs. With 10 or 11 it is luck, below that close to never |
| 12 or more | Holds back about one in three as proof | Verified |

   The docs and `limits.verified_cases_min` say that 6 cases can be enough for "Verified". Don't promise it; import more real failures instead. A case is held back only if another failing case fails the same sub-goals. So when `held_back_scenario_keys` is `[]` and you see **all** the failing cases, nothing is held back, however many there are: tell the user before they pay. (`null` means that variations come first.) Exception: with `held_back_from: "locked_version"` the failing cases with `split: "test"` are the held-back ones, however few; "Verified" still needs 4 of them. Each Epoch also uses up its cases: those it searched on, even if it was stopped or failed, are never held back again in this environment. After one, strong proof needs new failures.
4. Check that the failures repeat. With `trials: 1` a flaky case looks like a real one, and an Epoch on cases that pass the second time ends as "Could not reproduce" after you paid for that step. `trials_passed` and `trials_total` of each scenario (`rows: "scenarios"`) show both. After a run with one trial, offer a cheap repeat first (paid): `run_environment` with `source_run_id`, `only: "failed"` and `trials: 3`. Then launch from the **first** run, whose passing cases the Epoch must protect.
5. `excluded_without_sub_goal_count` counts scenarios that failed only on evals. Epoch fixes failed sub-goals, so they are not targets.

Debug failures (`get_debug_failures`) groups the causes for you. It is useful, not required: it needs 15 connected calls, and an Epoch does not. Start it with `run_debug_failures` only after the user accepts the cost it shows. `not_requested` on a run that was read before means that calls were re-run since; starting again reads only those.

From the run until the launch, change nothing in the environment. When variations are needed, a newer scenario version or an unsaved draft blocks the launch until you run again.

## 3. Decide who writes the fix

| | Epoch's engine: `launch_epoch` | You: `submit_epoch_attempt` |
| --- | --- | --- |
| Best when | The cause is unclear, or it is wording: prompts and tool descriptions, several candidates worth trying | You can point at the line that is wrong, or the user does not want to pay for a search |
| Pays for | Engine models and check runs, up to the budget (default $15) | Check runs only, but every scenario runs up to 9 times. At default rates the reserve for a 30-scenario suite is about $15 for chat and $118 for voice, plus $3.60 for each evaluation on the environment |
| Needs | 3 failing cases | 1 failing case |
| Tries | A new launch each time | 4 per run, shared with **Verify a change** |
| Proof on unseen cases | Yes, from 12 failing cases; below that, usually limited | Only when your sign-in cannot read them; with a normal sign-in nothing is held back and the result is "Proven on the targets only" |

Say which one you recommend and why. For your own fix, continue in the coding-agent reference and come back at step 6.

## 4. Show the card, get a yes, launch

Show this in one message, then stop until the user answers. If they already approved a launch with a cap in dollars, launch and put the card in your report.

- the environment, the agent version, how many failing cases to fix and how many passing cases must keep passing
- what may change (`defaults.surfaces`; prompt and tools by default, settings and code only once they are on in the agent's **Constraints** tab) and the locked files
- the cap in dollars and hours (`defaults.budget_credits` ÷ 100, `defaults.max_minutes`), and whether it is enough. By default each check call reserves at least $0.05 for chat and $0.40 for voice, and a check that no longer fits the cap is refused. One pass over a 30-scenario voice suite reserves $12 of the default $15, and an Epoch makes several: for voice, propose a higher cap
- how it ships (`ship.path`), and `ship.blocked` if a pull request could not open. Fix that before launching, not after
- the best result it can reach, from the table above

Then call `launch_epoch`:

- `target_scenario_keys`: **exactly** `suggested.target_scenario_keys`. The platform adds the hidden cases back only when the set is identical. Leave one out and the hidden ones stay out too: 14 cases become 9, below 12, and you pay for variations and weaker proof. To drop a case while some are hidden, use the **Run Epoch** form in the app, or archive it and run again.
- `protected_scenario_keys`, `surfaces` and `locked_paths`: copy from `suggested` and `defaults`. You may narrow the surfaces. Leaving out one locked path is refused (`epoch_wider_than_agent`).
- `budget_credits` (required): the cap the user approved, 100 for each dollar.
- Leave out `allowed_models`, margins and `cost_limit_usd` unless the user asked. By default the agent stays on the models the run used and may get at most 25% slower or dearer (`defaults` shows this agent's own margins).

Never send a launch twice: after a timeout, read `list_epochs` first. For a GitHub agent, ask the team to hold merges to its branch until the pull request is open (step 6). It can take hours. Read `get_epoch` every few minutes (`step`, `spent_credits`, `estimated_seconds_remaining`), or send `notify_me: true`, give the user the Epoch ID and end your turn.

## 5. Read the verdict, not the state

`ready` says one candidate passed. Take `report.winner_candidate_id`, find it in `candidates`, and read in this order:

1. **Held-back check**: the status of the `held-back` tier in `verdict.tiers`, and `plan.held_back` for how many scenarios it covers. The status is all you get. `held_back_pass_rate` is **null for you even when the proof is strong**, and `wording.headline` then quotes the target rate. For the before and after rates and the **Overfit gap** (wide means that it learned the cases, not the problem), send the user to the Epoch's page.
2. **Its strength.** `plan.held_back` 0 is "Proven on the targets only"; `limited_validation: true` is "Limited validation"; only the rest is "Verified". `limited_validation: false` alone proves nothing, because it is also false when no case was held back.
3. **Target rate**, `verdict.target_pass_rate` as [before, after]. The search tuned for this number, so never offer it as the proof. It counts trials, not scenarios.
4. **What broke**: `must_pass_regressions`, `wording.caveats`, and `flaky_protected_text` for cases it could not be held to. A failed `must-pass` tier with an empty list means that the broken case is hidden from you.
5. **Skipped is not passed.** A `model-lock` tier that reads `skipped` was not measured. `ceilings` reads `skipped` when cost, reply time or both were not; its `parts` say which. The platform ships the winner all the same, so name the gap when you ask for the yes. The `ceilings` tier has `cost` and `latency` with `baseline` and `candidate`: that is the answer to "did it get cheaper".
6. **The change itself**, with `get_epoch_candidate_patch`. Look for what a test cannot see: names, dates or order numbers copied from the scenarios, a removed disclosure or safety line, wider tool access. Tell the user in plain words what changed.

No winner: name the check that stopped each candidate, from its `verdict.tiers`, and use the table in the endings reference. Launching the same request again buys the same answer; change the cases, the surfaces or the limits first.

## 6. Ship, after a yes

- **GitHub agent** (`ship.path` is `pull_request`): `open_epoch_candidate_pull_request`. It opens once and returns the same URL again. Anything below "Verified" opens as a draft. Reviewing and merging stay with the team.
- **Uploaded agent** (`make_default`): `make_epoch_candidate_default` moves the version the environment **tests**. It does not touch what customers talk to, so also give the user the patch for their own code. The outcome `validating` means a paid check runs first.
- `eval_grading: "pending"` refuses both; wait. Report any `eval_warnings`.
- **The agent moved.** `agent_moved_on: true` in `get_epoch`, or any commit on the agent's branch since the run, refuses the shipping (`fix_base_moved`). Apply the patch by hand, saved outside the repository:

```bash
git fetch origin && git switch -c epoch-fix <base commit>   # base_commit in the brief, or the end of agent.ref in get_epoch
git apply --check ../epoch.patch && git apply --index ../epoch.patch
git diff --cached --numstat                                 # must match wording.changes; without --index new files are missing here
```

  Commit, rebase on the branch, open a **draft** pull request with the verdict in its text, and say that the proof is for the base commit. For proof on the new code, needed before the merge if the rebase touched the same files, the user makes the new version the environment's default and clicks **Re-check the change** (paid) on the Epoch's page. An Epoch that wrote variations cannot be re-checked: run the new version and start a new Epoch.

## 7. Prove it on the version that shipped

Ask once for both paid steps: the version check and the run. `get_environment_run_plan` gives the run's price (`cost.high` ÷ 100 in dollars; with `cost.available: false` there is none, so say so and set `max_credits`).

1. After the merge, look for the new version in `list_agent_versions` (`agent.id` in `get_epoch`); if it is missing, call `change_agent_version` with `kind: "sync"`, and wait until `get_agent_version` shows its check passed.
2. `run_environment` with that `agent_version_id` and the same `trials` as the source run. Without the ID it tests the old default again.
3. `compare_environment_runs` with `runs` as "source run,new run". The fixed cases should pass and nothing should get worse.
4. Ask the user to click **Keep as must-pass** on the Epoch's page, so a later change that breaks these cases is caught. The page offers it only for a fix shipped from Future AGI. After a patch by hand, and with the user's yes, call `amend_environment_scenarios` with `{"op": "set_field", "scenario": "<key>", "field": "must_pass", "value": true}` for each fixed case, then `save_environment_drafts`. For a production issue, watch its count with the `futureagi-investigate` skill.

## Report

Lead with the result: fixed or not, the strength label, the held-back check (passed or failed, on how many scenarios), target rate before → after, what broke. Then the change in plain words, dollars spent against the cap, the pull request or patch, and what is not proven. Link the Epoch, the source run and the pull request.
