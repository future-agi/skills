---
name: futureagi-tracing
description: Add Future AGI tracing (traceAI, OpenTelemetry) to an LLM app and prove that traces arrive. Use for observability, logging LLM calls, fi_instrumentation, register(), OTLP, missing spans, or sending Claude Code, Codex or Cursor sessions to Future AGI.
---

# Future AGI tracing

traceAI is Future AGI's OpenTelemetry instrumentation. A framework instrumentor captures model calls, tools, retrieval and agent steps as spans, and `register()` sends them to a Future AGI **Observe** project. Your job is to instrument the existing call sites and prove the traces are complete, without changing what the app does.

**Another job?** Load that skill instead, if it is installed - what a coding agent wastes or gets wrong: `futureagi-coding-agent-audit`; why a traced app fails: `futureagi-investigate`.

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

- Python setup: `register()`, FITracer and decorators, context helpers, masking, flushing: [references/python.md](references/python.md)
- Python framework instrumentors, with package, class and call of the common ones and where to find the others: [references/python-frameworks.md](references/python-frameworks.md)
- TypeScript setup and packages, with their caveats: [references/typescript.md](references/typescript.md)
- Java, C#, raw OTLP, and bridging other OTel instrumentation (OpenLLMetry, OpenInference, LangSmith): [references/otlp-and-other-languages.md](references/otlp-and-other-languages.md)
- connecting coding agents (Claude Code, Codex, Cursor, Copilot and others) rather than an app, with content off: [references/coding-agents.md](references/coding-agents.md)
- credentials, MCP/SDK/REST access, packages, docs access: [references/platform.md](references/platform.md)

## Principles

- **Non-invasive.** Instrumentation sits on top of the app. Don't change control flow, prompts, response handling, the runtime (edge to node, for example) or the bundler to fit tracing in. Instrument at existing call sites; don't add wrapper modules or new abstraction layers.
- **Integrations first.** A framework instrumentor captures model, tokens, tools and span kinds with no extra code. Reach for manual spans (FITracer) only for steps no instrumentor covers.
- **Minimal and safe.** Add dependencies with the project's package manager (never edit lockfiles by hand). Touch only the files needed. Add `FI_API_KEY=` and `FI_SECRET_KEY=` placeholders to `.env.example`, and warn if `.env` isn't gitignored.

## Workflow

### 1. Orient

- Find the LLM entry points (model clients, agent frameworks, retrieval, tools) and which runtime each runs in. Match against the imports at the **call site**, not the top-level manifest; monorepos often run the AI feature in a different package.
- Check for existing instrumentation: `fi_instrumentation`, `traceai_`, `@traceai/`, other OpenTelemetry setup, Langfuse, LangSmith, OpenLLMetry. If OTel is already there, add Future AGI as an exporter (see [references/otlp-and-other-languages.md](references/otlp-and-other-languages.md)) rather than installing a second tracer provider.
- If you find several distinct entry points, ask which to instrument first. If you find one, name it back in one sentence ("instrumenting the chat handler in `api/chat.py`") and go on.

### 2. Plan and get approval

Pick the instrumentor package or packages from the framework table, list the files you'll touch, decide the project name (use `<app>-<env>`, such as `support-bot-prod`), and include what applies from this list:

| If the code shows... | Add | Why |
| --- | --- | --- |
| Chat history, threads, conversation IDs | `using_session(session_id)` | Groups turns into sessions in Observe |
| Authenticated users | `using_user(user_id)` with the app's real ID | Per-user debugging and cost |
| Several features or routes, tenants, plans | `using_metadata({...})` or `using_tags([...])` | Lets you slice dashboards, evals and alerts |
| Prompts managed in Future AGI | `using_attributes(prompt_template=..., prompt_template_label=...)` | Compares quality by prompt version |
| PII or secrets in prompts | `TraceConfig(...)` or `FI_HIDE_*` / `FI_PII_REDACTION=true`. Not every integration honors these (see the Python reference), so verify | Keeps sensitive data out of traces |
| Custom steps (routing, post-processing) | FITracer spans with a `fi_span_kind` | Shows which step failed |

Use real IDs, never placeholders like `"user_123"`. If the call site can't reach a real identity, ask what to use.

### 3. Implement

Follow [references/python.md](references/python.md) or [references/typescript.md](references/typescript.md) exactly. The four mistakes that silently drop traces:

1. **Not passing the provider.** `register()` doesn't set the global tracer provider by default, so `Instrumentor().instrument()` with no `tracer_provider=` captures **nothing**. Pass `tracer_provider=trace_provider` to every instrumentor, or call `register(..., set_global_tracer_provider=True)`, which LiveKit and Pipecat require.
2. **Using the wrong project type.** `register()` defaults to `ProjectType.EXPERIMENT`. For app or production tracing, pass `project_type=ProjectType.OBSERVE`. OBSERVE projects reject `project_version_name`.
3. **Loading keys too late.** Both `FI_API_KEY` and `FI_SECRET_KEY` are read once, when `register()` runs. Load `.env` before calling it. A missing key fails quietly.
4. **Exiting before the flush.** Scripts, notebooks, serverless handlers and CLIs must call `trace_provider.force_flush()` before returning. Servers must call `trace_provider.shutdown()` in their shutdown hook: `register()` flushes at a normal exit only, and a container stop (SIGTERM) is none.

Also: `pip install traceai` installs an unrelated package. The packages are `fi-instrumentation-otel` plus `traceAI-<framework>`.

### 4. Run and audit the traces yourself (required)

Instrumentation isn't done when the code compiles.

1. Run the instrumented path end to end, so at least one real request produces a trace. If you can't run it, ask the user to trigger it and tell you when.
2. Fetch the trace you just created: with MCP, `list_projects` (find the project by name), then `search_traces` for the last 15 minutes, then `get_trace`. Without MCP, ask the user to open Observe at https://app.futureagi.com/dashboard/observe.
3. Audit it against this baseline and fix every gap, then re-run and re-fetch:

| Check | Look for |
| --- | --- |
| It arrived in the right project | Project name and type OBSERVE |
| Hierarchy | One trace per request, with steps nested (agent → llm/tool/retriever) and not flat or split into several traces |
| Span kinds | `llm` for model calls, `tool`, `retriever`, `agent`, `chain` for the rest, not everything `unknown` |
| Model and tokens | Model name and token counts on `llm` spans (cost depends on them) |
| Input and output | Readable user input and final output on the root or the relevant spans, not empty or raw argument dumps |
| Session, user, metadata | Present on the spans, with real values |
| Sensitive data | Masked where the plan said it would be |
| Errors | A forced failure shows up as span status `ERROR` with the exception recorded |

4. Report what you instrumented, what the audit found and fixed, and link the final trace.

### 5. Next steps to offer

- Online evals on these traces, plus alerts (the `futureagi-evals` skill).
- Error feed and dashboards for triage (the `futureagi-investigate` skill).
- Connecting the Future AGI MCP server so the coding agent can query traces directly (see the `futureagi` skill's MCP setup).

## Troubleshooting

| Symptom | Likely cause |
| --- | --- |
| No traces at all | No `tracer_provider=` passed, keys missing when `register()` ran, the process exited before flushing, or a wrong address on a self-hosted instance (`FI_TRACES_URL`, or `FI_BASE_URL`, must point at the collector, `:4318`) |
| Traces in an "experiment" project | `project_type` left at its default |
| LiteLLM calls missing | `from litellm import completion` ran before instrumenting. Instrument first, or call `litellm.completion` |
| Session or user missing on some spans | Either the spans came from a raw OpenTelemetry tracer (some integrations use one), or the helper decorates an `async def` with `fi-instrumentation-otel` below 1.3.2, or a generator with a version below 1.5.3. Upgrade, or use `with` or `async with` inside the function |
| Some Anthropic calls have no span | `traceAI-anthropic` up to 0.1.14 records only `messages.create`, not `messages.stream()`, `messages.parse()` or `beta.messages`. Upgrade to 0.1.15 or later. If you can't, see the framework notes in the Python reference |
| Streamed OpenAI calls have no tokens or cost | The request lacks `stream_options={"include_usage": True}` |
| A stdio MCP server breaks after adding tracing | `register()` prints a banner, and `fi-instrumentation-otel` up to 1.5.2 prints it to stdout. Upgrade, or pass `verbose=False` |
| A streamed call has no span | The app left the stream early and did not close it. The span is sent when the stream is read to its end or closed, so use `with stream:` or `stream.close()` |

More: https://docs.futureagi.com/docs/observe/troubleshooting/missing-attributes
