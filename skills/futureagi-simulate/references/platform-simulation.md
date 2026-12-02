---
name: futureagi-platform-simulation
description: Run simulations on the Future AGI platform over MCP or the SDK - agents and their versions, test environments and their scenarios, runs, calls and analytics, for chat and voice agents.
---

# Platform simulation

Docs hub: https://docs.futureagi.com/docs/simulation. Concepts: https://docs.futureagi.com/docs/simulation/concepts/understanding-simulation

## Objects

| Object | What it is | MCP |
| --- | --- | --- |
| Agent | The agent under test: a platform agent (Vapi, Retell, LiveKit, or one reached by phone) or a code agent (a GitHub repository or an uploaded folder) | `list_agents`, `get_agent`, `scan_agent_source`, `connect_agent`, `create_agent` (registers only) |
| Agent version | A checked snapshot of the agent. Every change makes one through the version engine | `change_agent_version`, `list_agent_versions`, `get_agent_version`, `set_production_version` |
| Environment | A built test world for one agent: actors, scenarios and a suite, each versioned | `preflight_environment_build`, `get_build_preflight`, `create_environment_build`, `get_environment_build`, `get_harness_environment` |
| Scenario | One situation in an environment, with personas and an expected outcome | `list_harness_scenarios`, `amend_environment_scenarios`, the `*_environment_drafts` tools |
| Run | One run of an environment's scenarios. It fans out into one call per scenario and trial | `get_environment_run_plan`, `run_environment`, `list_environment_runs`, `list_test_executions` |
| Call | One conversation of a run, with transcript, tool calls and checks | `list_run_calls`, `get_call_execution`, `get_run_analytics` |

## Flow over MCP

Read each tool's schema on the live server before calling it; the descriptions carry the exact request bodies. These tools replace the older scenario and run-test tools (`create_scenario`, `create_simulation_test`, `run_simulation` and the rest). If the server still lists those, it predates this flow.

1. Get the agent ready.
   - Platform agent: go straight to step 2. The build creates the agent and its first version. An agent registered with `create_agent` can't be built into an environment.
   - Code agent: `scan_agent_source`, poll `get_agent_scan`, then `connect_agent` with the subfolder and entry the scan found. Poll `get_agent_version` until its check passes, show the user what `get_agent_reading` found, and confirm it with `confirm_agent_found_check`. Make every later change with `change_agent_version`.
2. Check, then build. The build costs credits, so get approval.
   - Platform agent: `preflight_environment_build` with the platform body. Provider keys go in `credential_values`, which are write-only. Build only when `ready_to_submit` is true, by sending the same body to `create_environment_build`.
   - Code agent: `get_build_preflight` for the version. Build only when `ok` is true, with the version body on `create_environment_build`.
   - Send a fresh UUID as the `Idempotency-Key`, and reuse it only to retry the same build.
3. Poll `get_environment_build` until the build finishes, then read `get_harness_environment` and `list_harness_scenarios`. Review the scenarios with the user. Change them with `amend_environment_scenarios`, then `review_environment_drafts`, `validate_environment_drafts` and `save_environment_drafts`.
4. Run, after approval: `get_environment_run_plan`, then `run_environment` with a fresh `idempotency_key`. Omit `scenario_ids` to run the whole suite.
5. Poll `list_run_calls` until the run finishes, open failed calls with `get_call_execution`, then read `get_run_analytics`. `list_environment_runs` and `compare_environment_runs` cover earlier runs.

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

- Return an `AgentResponse(content=..., tool_calls=[...], tool_responses=[...])` when the turn used tools, so tool-call evals have data.
- Keep conversation state keyed on `input.thread_id`. The callback is called once per turn.
- Conversations end at the scenario's end condition, or after 50 turns.
- Log exceptions yourself: the dashboard shows only a generic error.
- Docs: https://docs.futureagi.com/docs/simulation/guides/run-chat-simulation and https://docs.futureagi.com/docs/simulation/reference/sdk-api

## Voice agents

- Providers and limits: https://docs.futureagi.com/docs/simulation/reference/voice-providers. Calls are capped at 30 minutes, `livekit_max_concurrency` is at most 25, and voice runs are plan-gated.
- Running LiveKit agents from code needs `pip install "agent-learning-kit[livekit]"` and the user's own LiveKit deployment.
- Call metrics (latency, interruptions, talk ratio): https://docs.futureagi.com/docs/simulation/reference/call-metrics

## Reading results

- Start with the analytics: completion counts (calls connected, or chats completed), system metrics, then the average per eval.
- Then open the failed calls. Transcripts and recordings (voice) are per call.
- Tool-call results appear only when `enable_tool_evaluation` is on: https://docs.futureagi.com/docs/simulation/guides/evaluate-tool-calls
- "Fix my agent" suggests fixes from failed calls: https://docs.futureagi.com/docs/simulation/guides/fix-my-agent. Treat its suggestions as hypotheses and re-run to confirm.
