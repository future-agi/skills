---
name: futureagi-concepts
description: The Future AGI object model - what each object is, how objects connect, and which SDK or MCP surface owns it.
---

# Future AGI concepts

## Hierarchy

**Organization** → **workspaces** → **projects** and other objects.

- Organization roles: Owner, Admin, Member, Viewer. Workspaces have their own roles, members, AI providers, integrations and usage.
- API keys (`FI_API_KEY`, `FI_SECRET_KEY`) belong to the organization. Gateway keys (`sk-agentcc-...`) are separate.
- Projects are created by `project_name` on the first trace. An **observe** project holds production traffic; an **experiment** project holds runs compared by version.

## Objects

| Object | What it is | Connected to | Surface |
| --- | --- | --- | --- |
| Trace / span | One request, and one step within it (llm, tool, retriever, agent, chain, ...) | Project; session and user attributes | traceAI; MCP `observability` |
| Session | The traces of one conversation (`session.id`) | Project | MCP `list_sessions`, `get_session` |
| User | The end user (`user.id`), with per-user traces and cost | Project | Observe → Users |
| Eval template | An evaluator definition: built-in (Turing) or custom (`llm`, `code` or `agent` type) | Used by everything below | `fi.evals`; MCP `evaluations` |
| Eval config | A template bound to a project, with a field mapping | Eval task | MCP `create_eval_config` |
| Eval task | Online scoring of spans, traces, sessions or voice calls (continuous or historical, sampled) | Project + eval configs | MCP `create_eval_task` |
| Composite eval | A weighted roll-up of several templates | Datasets, experiments | Docs: evaluation/concepts/composite-evals |
| Dataset | Columns and rows (static, or dynamic: prompt output, eval result) | Experiments, optimization, simulation scenarios | `fi.datasets`; MCP `datasets` |
| Experiment | Prompt or agent × model variants run over one dataset and scored by the same evals | Dataset, prompt versions | MCP `create_experiment` |
| Prompt template | Versions (draft, then committed) and labels (`Production`, `Staging`, ...) | Linked to traces by template attributes | `fi.prompt`; MCP `prompts` |
| Knowledge base | Documents for grounding evals and agents | Evals, simulation agents | `fi.kb` |
| Agent / agent version | The agent under simulation test (voice or text), and its checked snapshots | Environments, runs | MCP `agents`, `simulation` |
| Environment / scenario | A built test world for one agent, and its conversations (persona × situation × expected outcome) | Runs | MCP `create_environment_build`, `amend_environment_scenarios` |
| Run / call | One run of an environment's scenarios against an agent version, and each conversation in it | Analytics | MCP `run_environment`, `list_run_calls`, `get_run_analytics` |
| Optimization run | An optimizer searching prompt variants over a dataset column with evals | Dataset (Run Prompt column) | MCP `optimization`; `fi.opt` |
| Annotation queue / label / score | Human review items, the rubric fields, and the recorded judgments | Traces, spans, dataset rows | `fi.queues`, `fi.annotations`; MCP `annotations` |
| Error cluster | A grouped production failure with severity, status and fix layer, from the scanner or from evals | Traces | MCP `error_feed` |
| Alert rule | Threshold or anomaly rule on a metric | Project metrics, eval scores | MCP `list_alert_rules` |
| Dashboard / widget | Saved metric views | Observability, dataset and simulation metrics | MCP `dashboards` |
| Gateway, virtual key, guardrail rule | Agent Command Center routing, per-app keys and limits, request-time checks | Request logs, sessions | `agentcc`; MCP `gateway` |
| Agent Playground workflow | No-code agent graphs built in the app | Simulation, evals | Docs: agent-playground |

## How the loop connects

```
production traces ──► error clusters / online eval tasks ──► alerts
       │                                   │
       └──► datasets (from traces) ──► experiments ◄── prompt versions
                     │                     │
                     ├──► optimization runs ─┘
                     └──► simulation scenarios ──► run tests ──► executions
```

## Engines and models

- **Turing** models (`turing_flash`, `turing_small`, `turing_large`) are Future AGI's judge models for cloud evals.
- **Local metrics** in `agent-learning-kit` run offline.
- **LLM-as-judge** goes through LiteLLM with your provider keys.
- Bring-your-own judge models are set up per workspace: https://docs.futureagi.com/docs/evaluation/guides/custom-models
