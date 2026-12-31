# Capability index

<!-- Generated from capabilities.json by scripts/capabilities.py. Do not edit. -->

What the skills in this repo cover, by stage of the agent lifecycle. **Workflow** means a skill carries
guidance for the task. **Pointer only** means it is mentioned, with no procedure of its own. The skills
are specific to Future AGI; general coding tasks are out of scope.

## Set up and orient

| Capability | Skill | Depth | Where |
| --- | --- | --- | --- |
| Platform concepts and object model | `futureagi` | Workflow | [concepts.md](skills/futureagi/references/concepts.md) |
| MCP server connection | `futureagi` | Workflow | [mcp-setup.md](skills/futureagi/references/mcp-setup.md) |
| Self-hosted deployment | `futureagi` | Workflow | [self-hosting.md](skills/futureagi/references/self-hosting.md) |
| Reporting a problem with a skill | `futureagi` | Workflow | [skill-feedback.md](skills/futureagi/references/skill-feedback.md) |

## Observe

| Capability | Skill | Depth | Where |
| --- | --- | --- | --- |
| Python tracing: setup, context, manual spans, masking | `futureagi-tracing` | Workflow | [SKILL.md](skills/futureagi-tracing/SKILL.md), [python.md](skills/futureagi-tracing/references/python.md) |
| Python framework and model provider instrumentation | `futureagi-tracing` | Workflow | [python-frameworks.md](skills/futureagi-tracing/references/python-frameworks.md) |
| TypeScript and JavaScript tracing | `futureagi-tracing` | Workflow | [typescript.md](skills/futureagi-tracing/references/typescript.md) |
| OTLP, Java, C# and existing instrumentation | `futureagi-tracing` | Workflow | [otlp-and-other-languages.md](skills/futureagi-tracing/references/otlp-and-other-languages.md) |
| Tracing coding agents | `futureagi-tracing` | Workflow | [coding-agents.md](skills/futureagi-tracing/references/coding-agents.md) |

## Evaluate

| Capability | Skill | Depth | Where |
| --- | --- | --- | --- |
| Choosing metrics and evaluators | `futureagi-evals` | Workflow | [SKILL.md](skills/futureagi-evals/SKILL.md), [choose-an-evaluator.md](skills/futureagi-evals/references/choose-an-evaluator.md) |
| Datasets and experiments | `futureagi-evals` | Workflow | [datasets-and-experiments.md](skills/futureagi-evals/references/datasets-and-experiments.md) |
| Judge calibration and human annotation | `futureagi-evals` | Workflow | [judge-calibration.md](skills/futureagi-evals/references/judge-calibration.md) |
| Online evals on production traces | `futureagi-evals` | Workflow | [online-evals.md](skills/futureagi-evals/references/online-evals.md) |
| CI and release gates | `futureagi-evals` | Workflow | [ci-gates.md](skills/futureagi-evals/references/ci-gates.md) |

## Test before release

| Capability | Skill | Depth | Where |
| --- | --- | --- | --- |
| Platform simulation of chat and voice agents | `futureagi-simulate` | Workflow | [SKILL.md](skills/futureagi-simulate/SKILL.md), [platform-simulation.md](skills/futureagi-simulate/references/platform-simulation.md) |
| Local simulation, red-teaming and replay | `futureagi-simulate` | Workflow | [local-simulation.md](skills/futureagi-simulate/references/local-simulation.md) |

## Debug

| Capability | Skill | Depth | Where |
| --- | --- | --- | --- |
| Production failure investigation | `futureagi-investigate` | Workflow | [SKILL.md](skills/futureagi-investigate/SKILL.md), [mcp-tools.md](skills/futureagi-investigate/references/mcp-tools.md) |
| Failure taxonomy from raw traces | `futureagi-investigate` | Workflow | [failure-analysis.md](skills/futureagi-investigate/references/failure-analysis.md) |

## Improve

| Capability | Skill | Depth | Where |
| --- | --- | --- | --- |
| Eval-driven improvement loop | `futureagi-agent-improvement` | Workflow | [SKILL.md](skills/futureagi-agent-improvement/SKILL.md), [loop-checklist.md](skills/futureagi-agent-improvement/references/loop-checklist.md) |
| Prompt optimization | `futureagi-agent-improvement` | Workflow | [optimize.md](skills/futureagi-agent-improvement/references/optimize.md) |

## Manage prompts

| Capability | Skill | Depth | Where |
| --- | --- | --- | --- |
| Moving hardcoded prompts into versioned templates | `futureagi-prompts` | Workflow | [SKILL.md](skills/futureagi-prompts/SKILL.md), [migrate-prompts.md](skills/futureagi-prompts/references/migrate-prompts.md) |
| Changing and promoting a managed prompt | `futureagi-prompts` | Workflow | [change-a-prompt.md](skills/futureagi-prompts/references/change-a-prompt.md) |

## Route and protect

| Capability | Skill | Depth | Where |
| --- | --- | --- | --- |
| Pointing LLM clients at the gateway | `futureagi-gateway` | Workflow | [SKILL.md](skills/futureagi-gateway/SKILL.md), [clients.md](skills/futureagi-gateway/references/clients.md) |
| Routing, fallbacks, caching, budgets, MCP and A2A | `futureagi-gateway` | Workflow | [features.md](skills/futureagi-gateway/references/features.md) |
| Runtime guardrails | `futureagi-gateway` | Workflow | [protect.md](skills/futureagi-gateway/references/protect.md) |

## Migrate

| Capability | Skill | Depth | Where |
| --- | --- | --- | --- |
| Cutting over from another platform | `migrate-to-futureagi` | Workflow | [SKILL.md](skills/migrate-to-futureagi/SKILL.md), [source-platforms.md](skills/migrate-to-futureagi/references/source-platforms.md) |
| Moving assets and proving parity | `migrate-to-futureagi` | Workflow | [assets-and-parity.md](skills/migrate-to-futureagi/references/assets-and-parity.md) |

## Thin coverage

| Capability | Skill | Depth | Where |
| --- | --- | --- | --- |
| Knowledge bases | `futureagi` | Pointer only | [concepts.md](skills/futureagi/references/concepts.md) |
| Usage and cost overview | `futureagi-investigate` | Pointer only | [mcp-tools.md](skills/futureagi-investigate/references/mcp-tools.md) |
| Alert rules | `futureagi-evals` | Pointer only | [online-evals.md](skills/futureagi-evals/references/online-evals.md) |
| Organizations, workspaces and roles | `futureagi` | Pointer only | [concepts.md](skills/futureagi/references/concepts.md) |
| Falcon AI, the in-app assistant | `futureagi` | Pointer only | [SKILL.md](skills/futureagi/SKILL.md) |
