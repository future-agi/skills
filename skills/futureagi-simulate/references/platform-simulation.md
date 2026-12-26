---
name: futureagi-platform-simulation
description: Run simulations on the Future AGI platform over MCP or the SDK - agent definitions and versions, scenarios, personas, run tests, executions and analytics, for chat and voice agents.
---

# Platform simulation

Docs hub: https://docs.futureagi.com/docs/environments. Concepts: https://docs.futureagi.com/docs/environments/concepts/understanding-environments

## Objects

| Object | What it is | MCP |
| --- | --- | --- |
| Agent definition | The agent under test. `agent_type` is `voice` or `text` | `list_agents`, `get_agent`, `create_agent` (creates the first active version), `update_agent` |
| Agent version | A frozen snapshot. Exactly one is active, and edits don't create one | `create_agent_version` |
| Persona | A simulated user. There are 18 built-ins plus custom ones; they're typed voice or chat | None for creating personas. Attach them through `create_scenario.personas` or `add_persona_automatically` |
| Scenario | A flow plus rows. Each row (persona + situation + expected outcome) is one conversation. `kind` is `dataset` (default), `script` or `graph` | `list_scenarios`, `get_scenario`, `create_scenario`, `update_scenario` |
| Run test | Agent version + scenarios + evals. Creating one doesn't execute it | `list_simulation_tests`, `get_simulation_test`, `create_simulation_test` |
| Test execution | One attempt at a run test. It fans out into one call per scenario row | `run_simulation`, `list_test_executions`, `get_test_execution`, `get_test_execution_analytics` |

## Flow over MCP

1. Find or create the agent with `list_agents` or `create_agent` (`agent_name`, `agent_type`, `commit_message`, plus connection fields).
   - Voice: `provider`, `assistant_id`, `api_key`, `contact_number`, or the `livekit_*` / `websocket_*` fields.
   - Chat: the agent is answered by your code, so it needs only a name and type.
2. Create the scenario with `create_scenario` (`name`, `agent_definition_id`, `personas` or `add_persona_automatically`, `no_of_rows` from 10 to 20,000, default 20, and up to 10 `custom_columns`). Generation is **asynchronous**, may cost credits and needs a plan entitlement. Poll `get_scenario` until the rows exist, then review them with the user.
3. Create the run test with `create_simulation_test` (`name`, `agent_definition_id`, `scenario_ids`, optional `agent_version`, `eval_config_ids` or `evaluations_config[]` where each needs a `template_id`, and `enable_tool_evaluation`).
4. Execute it (this costs credits, so get approval):
   - Voice: `run_simulation` with `run_test_id` (omit `scenario_ids` to run every scenario). It returns an `execution_id`.
   - Chat: run `TestRunner` from the user's code (below). Calling `run_simulation` on a chat run test isn't a documented path, so don't rely on it.
5. Poll `get_test_execution` (statuses go pending → running → evaluating → completed, failed or cancelled). Read per-call transcripts and scores with `limit` up to 100 per page, then call `get_test_execution_analytics`.

`filters`, `row_groups` and `group_keys` on `get_test_execution` are JSON strings (default `"[]"`).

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
