---
name: futureagi-tracing
description: Instrument an LLM app or agent with Future AGI tracing (traceAI, OpenTelemetry-based) - pick the framework instrumentor, register the tracer, add sessions, users, metadata and prompt versions, mask sensitive data, and verify the traces actually arrive. Also covers raw OTLP export and tracing coding agents (Claude Code, Cursor, Copilot CLI). Use when the user wants observability, tracing, monitoring or logging of LLM calls with Future AGI, mentions traceAI, fi_instrumentation, register() or Observe, or traces are missing or incomplete.
---

# Future AGI tracing

traceAI is Future AGI's OpenTelemetry instrumentation. A framework instrumentor captures model calls, tools, retrieval and agent steps as spans, and `register()` sends them to a Future AGI **Observe** project. Your job is to instrument the existing call sites and prove the traces are complete, without changing what the app does.

<!-- BEGIN shared/ground-rules.md (edit there, then run scripts/sync_shared.py) -->
## Ground rules

- **Installed code beats this skill, and this skill beats stale docs.** Before writing code against a Future AGI SDK, confirm the names against the installed package (import it, read `help()`), or fetch the current docs page. `references/platform.md` explains how.
- **Retired packages.** `ai-evaluation`, `agent-opt` and `agent-simulate` are retired. Install `agent-learning-kit` instead; it keeps the same `fi.evals`, `fi.opt` and `fi.simulate` imports. Many docs pages still show the old `pip install` lines, so translate them rather than copying them.
- **One `fi` distribution per environment.** `futureagi` (prompts, datasets, knowledge bases, annotation queues) and `agent-learning-kit` (evals, Protect, simulate, optimize) both ship `fi/utils`. Installing both into one environment breaks whichever was installed first. Keep them in separate environments (for example the app and the eval/CI job), or use the MCP server or REST API for the other side.
- **Secrets stay out of the transcript.** Credentials are `FI_API_KEY` and `FI_SECRET_KEY`, and `FI_BASE_URL` is needed only for self-hosted instances. Check whether a key is set by name (`[ -n "$FI_API_KEY" ]`, or grep env files for the variable name). Never print a value, read one back, or ask the user to paste one into chat.
- **Data access order.** Use the Future AGI MCP tools when they're connected (call `whoami` first to confirm the org and workspace). Fall back to the SDK, then to the REST API.
- **Spend and shared state need a yes.** Get explicit approval before anything that uses model credits or changes what teammates see: running evals, prompts, simulations or optimizations; turning on continuous eval tasks; creating, updating or deleting shared objects.
- **Evidence over anecdote.** Count before concluding, state the time window, and link every object you create or cite.
<!-- END shared/ground-rules.md -->

## Use case specific references

- Python setup: `register()`, FITracer and decorators, context helpers, masking, flushing: [references/python.md](references/python.md)
- Python framework instrumentors, with every package, class and publish status: [references/python-frameworks.md](references/python-frameworks.md)
- TypeScript setup and packages, with their caveats: [references/typescript.md](references/typescript.md)
- Java, C#, raw OTLP, and bridging other OTel instrumentation (OpenLLMetry, OpenInference, LangSmith): [references/otlp-and-other-languages.md](references/otlp-and-other-languages.md)
- tracing coding agents (Claude Code, Cursor, Copilot CLI, OpenCode, Goose, Pi) rather than an app: [references/coding-agents.md](references/coding-agents.md)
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
| PII or secrets in prompts | `TraceConfig(...)` or `FI_HIDE_*` / `FI_PII_REDACTION=true` | Keeps sensitive data out of traces |
| Custom steps (routing, post-processing) | FITracer spans with a `fi_span_kind` | Shows which step failed |

Then plan for the evals they will run, because an eval can only score what the trace recorded. Ask once, offering a guess from the code: "What should a good answer do?" (for example: stick to the retrieved articles, call the right tool, resolve the conversation). Add a row to the plan for each answer:

| They want to check | The trace needs | How |
| --- | --- | --- |
| Answers stick to retrieved content (groundedness, context relevance) | The retrieved text on a `retriever` span | The framework instrumentor, or a FITracer retrieval span ([references/python.md](references/python.md)) |
| Tool choice and arguments | `tool` spans with their input and output | The instrumentor, or `@tracer.tool` |
| Whole conversations (resolution, coherence) | One real session ID on every turn | `using_session(session_id)` |
| The task end to end | The user's request and the final answer on the root span | An `agent` or `chain` root span with `set_input` and `set_output` |

Use real IDs, never placeholders like `"user_123"`. If the call site can't reach a real identity, ask what to use.

### 3. Implement

Follow [references/python.md](references/python.md) or [references/typescript.md](references/typescript.md) exactly. The four mistakes that silently drop traces:

1. **Not passing the provider.** `register()` doesn't set the global tracer provider by default, so `Instrumentor().instrument()` with no `tracer_provider=` captures **nothing**. Pass `tracer_provider=trace_provider` to every instrumentor, or call `register(..., set_global_tracer_provider=True)`, which LiveKit and Pipecat require.
2. **Using the wrong project type.** `register()` defaults to `ProjectType.EXPERIMENT`. For app or production tracing, pass `project_type=ProjectType.OBSERVE`. OBSERVE projects reject `project_version_name`.
3. **Loading keys too late.** Both `FI_API_KEY` and `FI_SECRET_KEY` are read once, when `register()` runs. Load `.env` before calling it. A missing key fails quietly.
4. **Exiting before the flush.** Scripts, notebooks, serverless handlers and CLIs must call `trace_provider.force_flush()` before returning. Long-running servers flush on exit through handlers that `register()` installs.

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
| Eval data | Every field the planned evals need holds content, for example the retrieved text on the `retriever` span |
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
| No traces at all | No `tracer_provider=` passed, keys missing when `register()` ran, the process exited before flushing, or a wrong `FI_BASE_URL` (self-hosted should point at the collector, `:4318`) |
| Traces in an "experiment" project | `project_type` left at its default |
| LiteLLM calls missing | `from litellm import completion` ran before instrumenting. Instrument first, or call `litellm.completion` |
| Session or user missing on some spans | The spans came from a plain OpenTelemetry tracer; context helpers apply to instrumentor and FITracer spans only |
| A stdio MCP server breaks after adding tracing | `register(verbose=True)` printed to stdout. Pass `verbose=False` |
| Streaming spans never end | The app breaks out of the stream early. Spans close only when the stream is exhausted |

More: https://docs.futureagi.com/docs/observe/troubleshooting/missing-attributes
