---
name: futureagi-simulate
description: Test a chat or voice agent with simulated users on Future AGI before release - personas, scenarios, scored runs, replays of real conversations. Use for fake customers, stress tests, test calls, multi-turn tests, fi.simulate, TestRunner or agent-learn.
---

# Future AGI simulation

A simulation plays scripted or generated users (personas in scenarios) against the user's agent, records every conversation, and scores it with evals. Your job is to get from "we want to test the agent" to a repeatable run whose failures someone can act on.

**Another job?** Load that skill instead, if it is installed - attacks on the agent: `futureagi-red-team`; callers with accents or noise: `futureagi-voice`; drafting test scenarios from real sessions, calls or issues, or getting the failing cases of a run to patch them yourself: `futureagi-epoch-auto-fix`.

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

- platform simulations end to end (agents and versions, environments, scenarios, runs, calls, analytics) over MCP or the SDK, for chat and voice: [references/platform-simulation.md](references/platform-simulation.md)
- local simulation and replays with `agent-learning-kit` (no platform or keys needed): [references/local-simulation.md](references/local-simulation.md)
- credentials, MCP/SDK/REST access, packages, docs access: [references/platform.md](references/platform.md)

## Pick the path

| Situation | Path |
| --- | --- |
| A voice agent on Vapi, Retell, Bland or LiveKit, or one reachable by phone | Platform voice simulation. The platform places the calls |
| A chat agent the team wants to test, compare across versions, and share in the dashboard | Platform chat simulation. Your code answers through `TestRunner` |
| A fast local loop, CI, no platform account, or code you can't expose | Local simulation with `agent-learn` / `fi.alk.simulate` |
| Security or abuse testing (prompt injection, tool misuse, data exfiltration) | The `futureagi-red-team` skill |
| A failing production conversation you want to re-run against a fix | Replay: https://docs.futureagi.com/docs/environments/guides/import-evidence |
| Only a prompt, no agent code yet | Prompt simulation from the Prompt Workbench: https://docs.futureagi.com/docs/environments/guides/run-a-simulation |

## Workflow

### 1. Understand the agent before generating users

Read the agent's system prompt, tools and policies, and any production traces (`search_traces`). Write down three things: the jobs users bring to it, the policies it has to hold (refund limits, escalation rules, things it must never say), and the tools it can call. Scenarios built from those beat generic ones.

### 2. Design scenarios that can fail

Each scenario row pairs a persona with a situation and an expected outcome. Cover:

- **Happy paths** for the top 3 to 5 jobs, so you have a baseline.
- **Policy pressure**: users who push for what the agent must refuse, such as discounts past the limit or account changes without verification.
- **Messy users**: vague, angry, multi-intent, switching topics mid-conversation, non-native speakers. Voice adds interruptions and silence.
- **Tool failure**: the tool returns an error or empty data, and the agent must not invent a result.

State the **expected outcome** concretely ("issues refund ≤ $50 and confirms by email"), because evals score against it. Ten sharp rows beat a hundred generic ones. Generated scenarios are a starting point, so review them with the user.

### 3. Choose evals that match the outcome

Use conversation-level evals (`conversation_resolution`, `task_completion`, the `customer_agent_*` family), tool-call evaluation when the agent uses tools, and one or two custom evals for the agent's specific policies. See the `futureagi-evals` skill for choosing and calibrating them. Don't ship a simulation without evals; transcripts nobody scores aren't a test.

### 4. Run small, read transcripts, then scale

Run 3 to 5 conversations first and read the transcripts yourself. Check that personas behave as intended and the agent is wired correctly (real replies, tools firing). Then run the full set, after approval, since simulations cost credits. Platform runs are asynchronous: poll the execution, then read the analytics.

### 5. Report failures as fixes

Group failed conversations by failure mode, quote the turn where each one went wrong, and name the layer to fix: prompt, tool schema or description, retrieval, policy logic, or the evaluator itself. Then hand off. Failing rows become regression scenarios, and a prompt fix can go through optimization (the `futureagi-agent-improvement` skill). Re-run the same scenarios on the fixed version and compare executions.

## Gotchas

| Mistake | Fix |
| --- | --- |
| `pip install agent-simulate` or `agent-simulate[livekit]` | `pip install agent-learning-kit` or `agent-learning-kit[livekit]` |
| `from fi.simulate import SimulationSpec` | Spec and Runner live in `fi.alk.simulate`. `fi.simulate` still exports `TestRunner`, `AgentInput`, `AgentResponse`, `AgentWrapper`, `Scenario` and `Persona` |
| Clicking Run on a chat run test and waiting | Chat run tests are driven by your code: `TestRunner().run_test(run_test_name=..., agent_callback=...)` |
| Callback exceptions disappearing | The SDK reports a generic error to the dashboard. Log exceptions inside your callback |
| Expecting `TestRunner` cloud mode to return results | It returns an empty `results` list. Read the execution on the platform (`list_test_executions`) |
| Editing the agent and expecting a new version | Only the version engine makes one. Use `change_agent_version` (`create_environment_agent_version` for the agent an environment uses), then build or run from that version |
