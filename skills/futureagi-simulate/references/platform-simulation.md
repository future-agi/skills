---
name: futureagi-platform-simulation
description: Run simulations on the Future AGI platform over MCP or the SDK - agents and their versions, test environments and their scenarios, runs, calls and analytics, for chat and voice agents.
---

# Platform simulation

Docs hub: https://docs.futureagi.com/docs/environments. Concepts: https://docs.futureagi.com/docs/environments/concepts/understanding-environments

## Objects

| Object | What it is | MCP |
| --- | --- | --- |
| Agent | The agent under test: a platform agent (Vapi, Retell, LiveKit, or one reached by phone) or a code agent (a GitHub repository or an uploaded folder) | `list_agents`, `get_agent`, `scan_agent_source`, `connect_agent`, `create_agent` |
| Agent version | A checked snapshot of the agent. Every change makes one through the version engine | `change_agent_version`, `list_agent_versions`, `get_agent_version`, `set_production_version` |
| Environment | A built test world for one agent: actors, scenarios and a suite, each versioned | `preflight_environment_build`, `get_build_preflight`, `create_environment_build`, `get_environment_build`, `get_harness_environment` |
| Scenario | One situation in an environment, with personas and an expected outcome | `list_harness_scenarios`, `amend_environment_scenarios`, the `*_environment_drafts` tools |
| Run | One run of an environment's scenarios. It fans out into one call per scenario and trial | `get_environment_run_plan`, `run_environment`, `list_environment_runs`, `list_test_executions` |
| Call | One conversation of a run, with transcript, tool calls and checks | `list_run_calls`, `get_call_execution`, `get_run_analytics` |

## Flow over MCP

Read each tool's schema on the live server before calling it; the descriptions carry the exact request bodies. These tools replace the older scenario and run-test tools. If the server has no `preflight_environment_build`, it predates this flow.

**Keep provider keys and secrets out of the chat.** An argument of a tool call is part of the transcript, whatever the server does with it. This holds for `credential_values`, `env_values`, `secret_values`, `api_key`, `livekit_api_key`, `livekit_api_secret` and `websocket_headers`. Let the user connect the agent in the app (**Agents > New agent**) and continue with its version, or send the key from the shell, where the variable is exported. With approval:

```bash
# body.json: the body of preflight_environment_build, without credential_values
jq '.credential_values = {VAPI_API_KEY: env.VAPI_API_KEY}' body.json |
curl --fail-with-body -sS "${FI_BASE_URL:-https://api.futureagi.com}/simulate/api/harness-jobs/preflight/" \
  -H "X-Api-Key: $FI_API_KEY" -H "X-Secret-Key: $FI_SECRET_KEY" \
  -H "Content-Type: application/json" --data-binary @- | jq .
```

Retell takes `RETELL_API_KEY`, LiveKit `LIVEKIT_API_KEY` and `LIVEKIT_API_SECRET`. The build takes the same body at `/simulate/api/harness-jobs/`, with an `Idempotency-Key` header. `create_agent` has its key fields at `/simulate/agent-definitions/create/`, and a code agent takes its secrets in `env_values` at `/simulate/agents/connect/`. To add or replace a secret later, send `{"kind": "credentials", "secret_values": {...}}` to `/simulate/agent-definitions/{agent_id}/versions/change/`, which is `change_agent_version`. All of these are POST.

1. Get the agent ready.
   - Platform agent: first check `list_agents` and `list_harness_environments` (with `agent_definition_id`). If the agent already has a `completed` environment, go to step 4. Otherwise go to step 2. The build creates the agent and its first version, or, for a Vapi or Retell assistant built before, adds a version to the agent it already made. A LiveKit or phone body also needs `target_system_prompt`: use the agent's `description` or ask the user. For an agent already registered in the app or with `create_agent`, don't ask for its keys again: poll `get_agent_version` until its check passes, call `get_build_preflight`, and when `ok` is true send the version body to `create_environment_build`. An agent stored without a key, URL or number can't be built.
   - Code agent: `scan_agent_source`, poll `get_agent_scan`, then `connect_agent` with the subfolder and entry the scan found, and `env_values` for the secrets among the scan's `env_names` that the agent needs to answer (its model key, for example). With secrets, the user connects it in the app or you send it from the shell, as above. Poll `get_agent_version` until its check passes. If it fails with a retryable `check_failure`, call `retry_agent_version` and poll again; otherwise fix what it names. Then show the user what `get_agent_reading` found, and confirm it with `confirm_agent_found_check`. Make every later change with `change_agent_version`.
2. Check, then build. The build costs credits, so get approval.
   - Platform agent: `preflight_environment_build` with the platform body. Provider keys go in `credential_values`, from the shell as above. A failed check is not always the body's fault: when its `detail` says to retry Preflight, or the agent did not join the test room yet, preflight again before changing the body. Build only when `ready_to_submit` is true, by sending the same body to `create_environment_build` (a LiveKit agent reached by phone sends its LiveKit keys to the preflight only).
   - Code agent: `get_build_preflight` for the version. Build only when `ok` is true, with the version body on `create_environment_build`.
   - Send a fresh UUID as the `Idempotency-Key`, and reuse it only to retry the same build.
3. Poll `get_environment_build` until the build finishes. If `status.failure` is set, tell the user its `person_message`; when its `retryable` is true, build again with a fresh `Idempotency-Key` (the old key returns the failed build). Then read `get_harness_environment` and `list_harness_scenarios`. Review the scenarios with the user. Change them with `amend_environment_scenarios`, then `review_environment_drafts`, `validate_environment_drafts` and `save_environment_drafts`.
4. Run, after approval: `get_environment_run_plan`, then `run_environment` with a fresh `idempotency_key`. Omit `scenario_ids` to run the whole suite.
5. Poll `list_run_calls` with the run's `test_execution_id` (from `run_environment`) until the run finishes, open failed calls with `get_call_execution`, then read `get_run_analytics` with the same ID. For earlier runs, `list_environment_runs` takes `run_test_id`, which is `overview.run.run_test_id` from `get_harness_environment`, not the environment ID. `compare_environment_runs` compares two runs.

## Chat agents through the SDK

`pip install agent-learning-kit`, with `FI_API_KEY` and `FI_SECRET_KEY` in the environment:

```python
import asyncio
from fi.simulate import TestRunner, AgentInput

async def agent_callback(input: AgentInput) -> str:
    user_text = input.new_message["content"] if input.new_message else ""
    return await my_agent.respond(user_text, history=input.messages)   # the user's real agent

asyncio.run(TestRunner().run_test(run_test_name="support-agent-chat",   # exact run test name
                                  agent_callback=agent_callback, concurrency=5))
```

- `run_test_name` is the exact name of a chat run test that already exists, made in the dashboard; the SDK code on its page shows the name. Each `run_test()` call starts a new run (test execution) of it and prints the run's ID, which is the `test_execution_id` for `list_run_calls` and `get_run_analytics`; `list_test_executions` also lists the run with its `run_test_name`.
- Return an `AgentResponse(content=..., tool_calls=[...], tool_responses=[...])` when the turn used tools, so tool-call evals have data.
- Keep conversation state keyed on `input.thread_id`. The callback is called once per turn.
- Conversations end at the scenario's end condition, or after 50 turns.
- Log exceptions yourself: the dashboard shows only a generic error.
- Docs: https://docs.futureagi.com/docs/environments/guides/run-a-simulation and https://docs.futureagi.com/docs/environments/quickstart

## Voice agents

- Providers and limits: https://docs.futureagi.com/docs/environments/reference/supported-agents. Calls are capped at 30 minutes, `livekit_max_concurrency` is at most 25, and voice runs are plan-gated.
- Running LiveKit agents from code needs `pip install "agent-learning-kit[livekit]"` and the user's own LiveKit deployment.
- Call metrics (latency, interruptions, talk ratio): https://docs.futureagi.com/docs/environments/reference/call-metrics

## Reading results

- Start with the analytics: completion counts (calls connected, or chats completed), system metrics, then the average per eval.
- Then open the failed calls. Transcripts and recordings (voice) are per call.
- Tool-call results appear only when `enable_tool_evaluation` is on: https://docs.futureagi.com/docs/environments/guides/add-evaluations
- "Fix my agent" suggests fixes from failed calls: https://docs.futureagi.com/docs/environments/guides/run-epoch. Treat its suggestions as hypotheses and re-run to confirm.
