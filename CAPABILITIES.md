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
| Counts, rankings, percentiles and before/after numbers with SQL | `futureagi-sql-analytics` | Workflow | [SKILL.md](skills/futureagi-sql-analytics/SKILL.md), [recipes.md](skills/futureagi-sql-analytics/references/recipes.md) |
| SQL columns, limits and error messages | `futureagi-sql-analytics` | Workflow | [sql-rules.md](skills/futureagi-sql-analytics/references/sql-rules.md) |
| Alerts and dashboards: create, prove and quiet | `futureagi-monitoring` | Workflow | [SKILL.md](skills/futureagi-monitoring/SKILL.md), [alert-rules.md](skills/futureagi-monitoring/references/alert-rules.md) |
| Alert baseline and replay on past data | `futureagi-monitoring` | Workflow | [baseline-queries.md](skills/futureagi-monitoring/references/baseline-queries.md) |

## Evaluate

| Capability | Skill | Depth | Where |
| --- | --- | --- | --- |
| Choosing metrics and evaluators | `futureagi-evals` | Workflow | [SKILL.md](skills/futureagi-evals/SKILL.md), [choose-an-evaluator.md](skills/futureagi-evals/references/choose-an-evaluator.md) |
| Datasets and experiments | `futureagi-evals` | Workflow | [datasets-and-experiments.md](skills/futureagi-evals/references/datasets-and-experiments.md) |
| Judge calibration | `futureagi-evals` | Workflow | [judge-calibration.md](skills/futureagi-evals/references/judge-calibration.md) |
| Online evals on production traces | `futureagi-evals` | Workflow | [online-evals.md](skills/futureagi-evals/references/online-evals.md) |
| CI and release gates | `futureagi-evals` | Workflow | [ci-gates.md](skills/futureagi-evals/references/ci-gates.md) |
| Label scheme and blind double-review queues | `futureagi-human-review` | Workflow | [SKILL.md](skills/futureagi-human-review/SKILL.md), [queue-setup.md](skills/futureagi-human-review/references/queue-setup.md) |
| Working an annotation queue | `futureagi-human-review` | Workflow | [run-a-queue.md](skills/futureagi-human-review/references/run-a-queue.md) |
| Reviewer agreement and better labelling rules | `futureagi-human-review` | Workflow | [agreement.md](skills/futureagi-human-review/references/agreement.md) |
| Checking a judge against people, golden dataset export | `futureagi-human-review` | Workflow | [judge-and-export.md](skills/futureagi-human-review/references/judge-and-export.md) |

## Test before release

| Capability | Skill | Depth | Where |
| --- | --- | --- | --- |
| Platform simulation of chat and voice agents | `futureagi-simulate` | Workflow | [SKILL.md](skills/futureagi-simulate/SKILL.md), [platform-simulation.md](skills/futureagi-simulate/references/platform-simulation.md) |
| Local simulation and replay | `futureagi-simulate` | Workflow | [local-simulation.md](skills/futureagi-simulate/references/local-simulation.md) |
| Red-teaming: threat list, attack runs, grading, regression set | `futureagi-red-team` | Workflow | [SKILL.md](skills/futureagi-red-team/SKILL.md), [run-and-grade.md](skills/futureagi-red-team/references/run-and-grade.md) |
| Attack sets and attack datasets | `futureagi-red-team` | Workflow | [attack-sets.md](skills/futureagi-red-team/references/attack-sets.md) |
| Attack scenarios as platform simulations | `futureagi-red-team` | Workflow | [platform-attacks.md](skills/futureagi-red-team/references/platform-attacks.md) |
| Voice agents: accents, noise and version comparison | `futureagi-voice` | Workflow | [simulate-and-compare.md](skills/futureagi-voice/references/simulate-and-compare.md) |

## Debug

| Capability | Skill | Depth | Where |
| --- | --- | --- | --- |
| Production failure investigation | `futureagi-investigate` | Workflow | [SKILL.md](skills/futureagi-investigate/SKILL.md), [mcp-tools.md](skills/futureagi-investigate/references/mcp-tools.md) |
| Failure taxonomy from raw traces | `futureagi-investigate` | Workflow | [failure-analysis.md](skills/futureagi-investigate/references/failure-analysis.md) |
| Voice calls: why a call went wrong | `futureagi-voice` | Workflow | [SKILL.md](skills/futureagi-voice/SKILL.md), [call-data.md](skills/futureagi-voice/references/call-data.md) |
| Voice agents on LiveKit, Pipecat or your own stack as calls | `futureagi-voice` | Workflow | [trace-your-own-agent.md](skills/futureagi-voice/references/trace-your-own-agent.md) |
| Scoring voice recordings | `futureagi-voice` | Workflow | [score-the-audio.md](skills/futureagi-voice/references/score-the-audio.md) |

## Improve

| Capability | Skill | Depth | Where |
| --- | --- | --- | --- |
| Eval-driven improvement loop | `futureagi-agent-improvement` | Workflow | [SKILL.md](skills/futureagi-agent-improvement/SKILL.md), [loop-checklist.md](skills/futureagi-agent-improvement/references/loop-checklist.md) |
| Prompt optimization | `futureagi-agent-improvement` | Workflow | [optimize.md](skills/futureagi-agent-improvement/references/optimize.md) |
| Where LLM cost and time go | `futureagi-reduce-cost` | Workflow | [SKILL.md](skills/futureagi-reduce-cost/SKILL.md), [spend-queries.md](skills/futureagi-reduce-cost/references/spend-queries.md) |
| Cutting LLM cost and latency | `futureagi-reduce-cost` | Workflow | [fixes.md](skills/futureagi-reduce-cost/references/fixes.md) |
| Proving a cost change with quality held | `futureagi-reduce-cost` | Workflow | [before-after.md](skills/futureagi-reduce-cost/references/before-after.md) |
| Epoch: launch, cost cap, verdict, shipping the fix | `futureagi-epoch-auto-fix` | Workflow | [SKILL.md](skills/futureagi-epoch-auto-fix/SKILL.md), [endings-and-refusals.md](skills/futureagi-epoch-auto-fix/references/endings-and-refusals.md) |
| Scenarios from real failures | `futureagi-epoch-auto-fix` | Workflow | [scenarios-from-failures.md](skills/futureagi-epoch-auto-fix/references/scenarios-from-failures.md) |
| Epoch with your own coding agent | `futureagi-epoch-auto-fix` | Workflow | [coding-agent-attempt.md](skills/futureagi-epoch-auto-fix/references/coding-agent-attempt.md) |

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

## Release and test agent tooling

| Capability | Skill | Depth | Where |
| --- | --- | --- | --- |
| Skills library: publish from a repository, versions and CI | `futureagi-skills-registry` | Workflow | [SKILL.md](skills/futureagi-skills-registry/SKILL.md), [repository-and-ci.md](skills/futureagi-skills-registry/references/repository-and-ci.md) |
| Skills library: test a version before it is promoted | `futureagi-skills-registry` | Workflow | [test-before-promote.md](skills/futureagi-skills-registry/references/test-before-promote.md) |
| Skills library: which agents load which version, unused skills | `futureagi-skills-registry` | Workflow | [loads-and-usage.md](skills/futureagi-skills-registry/references/loads-and-usage.md) |
| Auditing coding agents: wasted tokens, repeated failures, unused skills | `futureagi-coding-agent-audit` | Workflow | [SKILL.md](skills/futureagi-coding-agent-audit/SKILL.md), [changes.md](skills/futureagi-coding-agent-audit/references/changes.md) |
| Coding agent sessions on the platform, with private content | `futureagi-coding-agent-audit` | Workflow | [connect-and-privacy.md](skills/futureagi-coding-agent-audit/references/connect-and-privacy.md), [platform-queries.md](skills/futureagi-coding-agent-audit/references/platform-queries.md) |
| Testing an MCP server with real coding agents | `futureagi-mcp-testing` | Workflow | [SKILL.md](skills/futureagi-mcp-testing/SKILL.md), [requests-and-world.md](skills/futureagi-mcp-testing/references/requests-and-world.md) |
| Fixing tool names, descriptions and inputs from the score | `futureagi-mcp-testing` | Workflow | [fix-by-cause.md](skills/futureagi-mcp-testing/references/fix-by-cause.md) |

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
| Organizations, workspaces and roles | `futureagi` | Pointer only | [concepts.md](skills/futureagi/references/concepts.md) |
| Falcon AI, the in-app assistant | `futureagi` | Pointer only | [SKILL.md](skills/futureagi/SKILL.md) |
