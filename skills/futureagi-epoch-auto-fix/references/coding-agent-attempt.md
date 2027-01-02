---
name: futureagi-epoch-auto-fix-coding-agent-attempt
description: Fix a failed run yourself as the outside coding agent - set up a sign-in that keeps held-back cases hidden, read the brief, change the code on the right commit, submit the attempt over MCP or with the fagi CLI, read the verdict tier by tier, and use the four attempts well.
---

# Write the fix yourself

You change the agent's code on this machine; Future AGI runs it on the run's cases and gives a verdict. Guide: https://docs.futureagi.com/docs/environments/guides/fix-with-your-coding-agent

## 1. Settle the proof before you read anything

What your sign-in **can** read cannot be held back from you, so it decides the best result you can reach:

| Connection | Held-back cases | Best result |
| --- | --- | --- |
| MCP sign-in with any group beyond **Epoch** and **Context & Navigation**, or a normal API key | None; the brief says "This run holds no case back" | Proven on the targets only; the pull request opens as a draft |
| MCP sign-in with only those two groups | Yes | Verified, if at least 4 of the failing cases are among them |
| A `coding_agent` API key bound to the environment, with the CLI | Yes | The same |

If the user needs the stronger proof, stop: have them reconnect with less, then start a **new** conversation, because this one keeps whatever it has read. If the weaker proof is fine, go on and say so in the report. With the two-group sign-in you cannot list runs, so ask for the run's ID.

Whatever the connection: don't look for held-back cases, and don't try to work them out.

## 2. Read the brief

`get_epoch_coding_agent_brief` with `source_run_id`. It uses no attempt.

- `blocked` set: stop and give the user its message.
- `attempts`: 4 per run, `used` so far; a **Verify a change** on the same run counts too. After that the environment has to run again (paid, so ask).
- `failures`: one failed trial per case, with the reasons and the transcript. The end is where it usually goes wrong. An older server keeps only the **start** of a long transcript (it stops at `… [truncated]`): read the rest with `get_call_execution`, using the call's ID from `list_run_calls`.
- `base_commit`, `files`, `locked_paths`: what you build on, may change and must not touch.
- Not found, while `get_epoch_launch_options` works on the same ID: this deployment has coding-agent attempts turned off. Use `launch_epoch`, or ask the workspace admin.
- An older server writes its `instructions` for the CLI ("a file you leave out is deleted"). That is true for `fagi epoch submit` only. Over MCP a file you don't send stays as it is.

Read `defaults.surfaces` in `get_epoch_launch_options` too: the attempt must stay inside the agent's Constraints, and the brief does not list them. If the fix is in code and `code` is not there, the user has to turn it on in the agent's **Constraints** tab first. A change that fails the `static` check still uses up an attempt; a refusal at submit does not.

## 3. Change the agent

```bash
git status --short                                  # must be clean
git switch -c fix/<short-name> <base_commit>        # GitHub agent: the commit the run tested
```

Work on that commit, not on today's branch. You send whole files, so a file taken from a newer checkout carries every other edit in it into your change. Commit your change on that branch.

- Name the cause before you edit: the prompt line, tool description or code path that made these cases fail. One cause per attempt.
- Fix the behavior, not the wording of the cases. No names, dates or IDs from the scenarios in the prompt or the code.
- Keep the change small (2 MB as a patch is the limit), and leave the model, CI files (`.github`, `.circleci`, `.gitlab-ci.yml`) and locked files alone. A CI change is refused.
- Keep text files in UTF-8, and don't add line-ending or filter rules to `.gitattributes`.
- Test here first: run the repository's own tests, then replay the user turns of 3 failing and 2 passing conversations against the local agent. An attempt is slow and paid; a local replay is neither.

## 4. Submit, after a yes

The brief gives no price. Before you ask, estimate the reserve: (2 × targets + 9 × scenarios in the suite) × the cost of one conversation. By default the platform counts at least $0.05 for a chat and $0.40 for a voice call, and more when the source run cost more. Each evaluation set up on the environment adds 6 × scenarios × $0.02, which can be more than the calls. The reserve is a ceiling, not the bill. The attempt's cap is the reserve plus 25%. A later attempt on the same run reuses the baseline, so it reserves about a third less. A reserve above $500 is refused: run the environment on fewer scenarios first.

**Over MCP**, `submit_epoch_attempt`:

```json
{"source_run_id": "<test_execution_id>",
 "base_commit": "<base_commit from the brief>",
 "summary": "Ask for the order number before promising a refund",
 "files": [{"path": "agent/prompt.md", "content": "<the whole new file>"}],
 "deleted_paths": []}
```

- `base_commit` looks optional. For a GitHub agent it is required; leave it out only when the brief's is blank.
- Send the exact files you tested, whole, with the paths the brief uses.
- Leave `budget_credits` out. A cap below the reserve is refused.
- The answer's `id` is the attempt's Epoch ID. After a timeout, read `list_epochs` before sending again.

**With the CLI**, for binary files, files over 8 MB together, or a `coding_agent` key (`npm install -g @future-agi/cli`, checked with 0.3.1; it needs Node.js 22.15 or later):

```bash
fagi epoch submit --run <run_id> --dry-run
fagi epoch submit --run <run_id> --summary "Ask for the order number before promising a refund"
fagi epoch verdict <attempt_id> --wait --wait-timeout 9m    # safe to repeat
```

Run it at the top of the repository, on a branch from `base_commit`. The CLI sends the folder as it is now: a brief file missing from it is sent as deleted, so read the dry run. If it names a file git ignores, such as `.env`, ask the user; never add `--include-ignored` yourself. Type `fagi`, not `fi`, which is a shell keyword.

## 5. Read the verdict

Poll `get_epoch_attempt_verdict` with that `id` every few minutes until `state` is not `queued`, `running` or `stopping`. It can take tens of minutes.

1. Compare `changed_files` with `git diff --numstat <base_commit> HEAD` (without `HEAD`, new files that you did not commit are missing). If they differ, the verdict is about another change than the one you tested.
2. Read `tiers` in order. The first failed one is the reason:

| Failed tier | Meaning | Next change |
| --- | --- | --- |
| `static` | It does not apply, or touches something not allowed | Read its detail; fix the packaging, not the idea |
| `target` | The cases you saw still fail | The cause is wrong or only half fixed. Read the detail and the transcripts again |
| `held-back` | It fits the cases you saw and nothing else | Remove what is specific to them; state the rule the cases share |
| `must-pass` | It broke something that worked; see `must_pass_regressions` | Narrow the condition; the new rule fires too often |
| `repeats` | It worked only sometimes | Make it firmer: a check in code instead of a sentence in the prompt |
| `ceilings` | Slower or dearer than allowed | Shorter prompt, fewer calls |
| `model-lock` | It called a model outside the list | Go back to the run's model |

3. `counted: false`: the attempt ended before a verdict, uses none of the four, and the same change may be sent again.
4. `state: "ready"`: get the candidate's ID from `get_epoch` with the same ID (the verdict does not have it), read the strength label (step 5 of the skill) and ship from step 6.

Never spend an attempt to probe the checks. After two failures on the same tier, stop and show the user what both taught you: the cause may be another layer, or the test may be wrong. An identical change is refused as already checked.
