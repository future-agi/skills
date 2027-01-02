---
name: futureagi
description: Start here for Future AGI when no other futureagi-* skill fits - connect the MCP server, install skills, look up docs and concepts, choose between products. Use for questions about futureagi.com, traceAI or agent-learning-kit, or to set it up in a repo.
---

# Future AGI

Future AGI is an open-source (Apache 2.0) platform for the whole reliability loop of an AI agent: **observe** it in production, **evaluate** it, **simulate** users before release, **optimize** prompts and agents, **protect** it with guardrails, and **route** its model traffic through a gateway. Everything connects: traces feed datasets, datasets feed experiments and optimization, and evals run on all of them.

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

## Route to the right skill

If the matching skill is installed, follow it. If it isn't, use the docs links in that row and the references below. Users can install any skill with `npx skills add future-agi/skills --skill <name>`.

| The user wants to... | Skill | Start in the docs |
| --- | --- | --- |
| add tracing or observability, audit traces, fix missing spans, trace a coding agent | `futureagi-tracing` | https://docs.futureagi.com/docs/observe/quickstart |
| choose metrics, run evals, score datasets, compare variants, run online evals on traces, gate CI | `futureagi-evals` | https://docs.futureagi.com/docs/evaluation |
| find out why production is failing, triage errors, read conversations | `futureagi-investigate` | https://docs.futureagi.com/docs/error-feed |
| fix recurring failures end to end, optimize a prompt against real data, run an eval-driven loop | `futureagi-agent-improvement` | https://docs.futureagi.com/docs/optimization |
| test an agent with simulated users, voice test calls, replays | `futureagi-simulate` | https://docs.futureagi.com/docs/environments |
| move prompts out of code, version and label prompts, fetch them at runtime, tune a prompt | `futureagi-prompts` | https://docs.futureagi.com/docs/prompt |
| route LLM traffic through the gateway, fallbacks, caching, budgets, runtime guardrails, Protect | `futureagi-gateway` | https://docs.futureagi.com/docs/command-center |
| count, rank or compare numbers from production traces (SQL) | `futureagi-sql-analytics` | https://docs.futureagi.com/docs/observe |
| get alerted, tune or mute an alert, build a dashboard | `futureagi-monitoring` | https://docs.futureagi.com/docs/observe |
| make an app cheaper or faster and prove that quality held | `futureagi-reduce-cost` | https://docs.futureagi.com/docs/observe/concepts/token-and-cost |
| measure retrieval and grounding of a knowledge-base app | `futureagi-evals` | https://docs.futureagi.com/docs/evaluation/builtin/retrieval-metrics |
| find out why voice calls go wrong, score recordings | `futureagi-voice` | https://docs.futureagi.com/docs/observe/features/voice |
| have people label or review answers, measure agreement, check a judge against people | `futureagi-human-review` | https://docs.futureagi.com/docs/annotations |
| attack their own agent: jailbreaks, prompt injection, leaks, tool misuse | `futureagi-red-team` | https://docs.futureagi.com/docs/protect/guides/test-a-guardrail |
| let Epoch fix failing cases, or check their own patch on them | `futureagi-epoch-auto-fix` | https://docs.futureagi.com/docs/environments/guides/run-epoch |
| publish, promote, roll back or track agent skills in the skills library | `futureagi-skills-registry` | https://docs.futureagi.com/docs/cli/skills |
| find out what Claude Code, Codex or Cursor waste or get wrong | `futureagi-coding-agent-audit` | https://docs.futureagi.com/docs/integrations/coding-agents |
| test an MCP server they build, fix its tool names and descriptions | `futureagi-mcp-testing` | no page; the skill is the source |
| switch from Langfuse, LangSmith, Braintrust, Arize, Raindrop or Helicone | `migrate-to-futureagi` | https://docs.futureagi.com/docs/get-started/migrate/langfuse |

## References in this skill

- credentials, the three access planes (MCP, SDK, REST), current packages and the package conflict, docs access, self-hosted targets: [references/platform.md](references/platform.md)
- connecting the Future AGI MCP server in Claude Code, Cursor, Codex, VS Code, Windsurf or Claude Desktop: [references/mcp-setup.md](references/mcp-setup.md)
- the platform's objects and how they relate (projects, traces, eval templates, configs and tasks, datasets, experiments, prompts, agents, scenarios, error clusters, and more): [references/concepts.md](references/concepts.md)
- deploying Future AGI yourself (Docker Compose or Helm) and pointing apps at it: [references/self-hosting.md](references/self-hosting.md)
- reporting a problem with these skills: [references/skill-feedback.md](references/skill-feedback.md)

## "Set up Future AGI in this repo"

1. **Detect what's there.** Grep for `fi_instrumentation`, `traceai_`, `@traceai/`, `fi.evals`, `fi.prompt`, `agentcc`, `agent_learning`/`fi.alk`, `FI_API_KEY` and `AGENTCC_API_KEY`, and for other platforms' SDKs (Langfuse, LangSmith, Braintrust, Raindrop, Phoenix). Report what exists before proposing anything.
2. **Ask which outcome comes first** if the request doesn't say: see what the app does in production, measure quality, test before release, block bad inputs or outputs, or control model spend.
3. **Default order** when the user wants "everything":
   1. tracing (cheap, and creates the data everything else uses)
   2. online evals and alerts on that traffic
   3. datasets from real traces
   4. offline experiments and a CI gate
   5. simulation for conversational agents
   6. optimization
   7. gateway and guardrails, where model routing or runtime safety matters

   Do one step end to end, verify it, then propose the next.
4. **Connect MCP early.** It lets you verify each step yourself (fetch the trace you just produced, read the eval results) instead of asking the user to look. See [references/mcp-setup.md](references/mcp-setup.md).

## Answering questions about Future AGI

1. Check the routing table and this skill's references first. They include corrections the docs don't have yet.
2. Find the page in `https://docs.futureagi.com/llms.txt`, then read its clean source from `https://raw.githubusercontent.com/future-agi/docs/main/src/pages/docs/<path>.mdx`.
3. For a topic you can't locate, download `https://docs.futureagi.com/llms-full.txt` once and grep it.
4. For behavior questions ("does X support Y?"), the installed SDK, the MCP tool schemas and the source repos win over prose. The repos are https://github.com/future-agi/future-agi (platform), https://github.com/future-agi/traceAI, https://github.com/future-agi/agent-learning-kit, https://github.com/future-agi/futureagi-sdk and https://github.com/future-agi/agent-command-center-sdk.
5. Name your sources, and say when the docs and the code disagree.

## In the product

**Falcon AI** is the assistant inside the Future AGI app. It has its own skills and MCP connectors: https://docs.futureagi.com/docs/falcon-ai. When the user is working in the UI rather than code, point them to it. When they're in a coding agent, use the MCP server instead.
