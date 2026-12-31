---
name: futureagi-local-simulation
description: Simulate, red-team and replay an agent locally with agent-learning-kit (agent-learn CLI and fi.alk.simulate) - offline, CI-friendly, with JUnit/SARIF output.
---

# Local simulation with agent-learning-kit

`pip install agent-learning-kit` (add the `[livekit]` extra for voice). Local runs need no Future AGI keys; the agent under test needs its own model keys. Source and docs: https://github.com/future-agi/agent-learning-kit

## Start with the doctor

```bash
agent-learn doctor                 # offline environment check
agent-learn init --preset run      # scaffold a manifest (presets: ci, run, redteam, optimize, all)
agent-learn run manifests/run.json -o out.json --markdown report.md
```

`alk` is an alias for `agent-learn`. Example manifests list `required_env`. That's CI wiring metadata, and for bundled examples any placeholder value works.

## Wrapping the user's agent

**In a manifest**, `agent.type` is one of:

- `python`, which needs `agent.callable`, the `module:function` path to the user's code
- `http` or `openai_compatible`, for an endpoint
- `websocket`
- `llm`, a model plus `instructions`
- `framework`
- `tool_calling` / `react`
- `scripted` and `echo`, for smoke tests

Prefer `python` or `http`, which point at the real agent, over `llm`, which only approximates it.

**In code**, use the Spec and Runner (all names verified in 0.3.4):

```python
import fi.alk.simulate as S
report = await S.SimulationRunner().run(spec, target=agent)   # spec: S.SimulationSpec(...)
```

- The target can be any object with `async def call(self, input: AgentInput) -> str | AgentResponse`, or the result of `S.wrap_agent(agent, method=..., input_mode="auto" | "messages" | "text" | "dict" | "agent_input")`.
- `AgentInput` carries `thread_id`, `messages`, `new_message`, `turn_index`, `persona`, `situation`, `expected_outcome`, `tools`, `memory` and more.
- Spec reference: https://github.com/future-agi/agent-learning-kit/blob/main/docs/simulate/spec-and-runner.md
- Hosted runs block code-loading targets (`factory`, `framework`, `callable`). Use `http` or `system_prompt` targets there.

**Quick local text mode, no manifest**: `TestRunner().run_test(agent_callback=fn, topic="refund requests", num_scenarios=3)`. This uses local text simulation and needs no platform backend.

## Red-teaming

```bash
agent-learn redteam redteam_manifest.json --sarif redteam.sarif
```

Or build the manifest in code with `fi.alk.redteam.build_redteam_manifest(name=..., attacks=("prompt_injection",), surfaces=("tool",), agent=..., threshold=0.9, simulation_engine="local_text")` and run it with `redteam_manifest_file(path)`.

- Choose `attacks` and `surfaces` from the agent's real exposure. Untrusted text reaching the model through tools or retrieval is the usual hole.
- A red-team result proves a breaking input **exists**. A clean run doesn't prove there isn't one, so report it that way.
- Turn every successful attack into a regression case (`agent-learn promote-to-regression`) and a guardrail candidate (the `futureagi-gateway` skill, Protect).

Guide: https://github.com/future-agi/agent-learning-kit/blob/main/docs/redteam/red-team-anything.md

## Comparing and gating

- `agent-learn baseline` stores a baseline. `agent-learn compare` diffs a run against it, and `agent-learn report` renders a run.
- `--junit`, `--sarif` and `--markdown` make runs visible in CI. See the `futureagi-evals` skill's CI gates reference.
- `agent-learn replay` re-runs saved run, red-team, optimization or regression **manifests** (files, directories or globs). Point those manifests at the updated agent. Recorded failures must first become regression manifests.
- `agent-learn shrink` minimizes a verified, local-only **attack-evolution** counterexample into a replayable regression manifest. It doesn't accept arbitrary failed conversations.

## The harness: point it at an agent

`agent-learn harness` reads an agent's source, builds a world for its tools, and writes test scenarios that are each proven before they're kept. You drive it as a conversation (`harness chat`), or run its stages one at a time (`understand`, `build`, `scenarios`, `run`). Use it when the user wants scenarios generated from the code itself. Start here: https://github.com/future-agi/agent-learning-kit/blob/main/src/fi/alk/harness/README.md

## Keys

- `FI_API_KEY` and `FI_SECRET_KEY` take precedence over `AGENT_LEARNING_API_KEY`.
- `AGENT_LEARNING_API_KEY` reaches `fi.simulate` and `fi.opt` only after `fi.alk` is imported, so set the `FI_*` names when you mix them.
