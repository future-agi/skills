# Changelog

## 0.2.0 (unreleased)

Ten new skills, one job each:

- `futureagi-sql-analytics`: answers how many, how much, what share and which one is worst from production traces with SQL, with the traps that give a wrong number without an error, tested queries and a second check.
- `futureagi-monitoring`: choose what to watch, take a baseline and replay the threshold with SQL, create alert rules, prove that they fire and arrive, score live traffic within a budget, build a small dashboard, and quiet a noisy alert.
- `futureagi-reduce-cost`: find where LLM cost and time go, apply fixes in order of effect, test a smaller model on the same rows, and compare cost per good answer before and after.
- `futureagi-voice`: connect Vapi, Retell, Bland, LiveKit, Pipecat or phone agents, read reply delay, interruptions, silence and transcription errors per call and per turn, score the recording, test with accents and noise, and compare two versions fairly. Includes a wrapper that makes LiveKit and Pipecat sessions appear as calls.
- `futureagi-human-review`: label scheme with examples, sampling and reviewers, annotation queues for blind double review, agreement with a bundled script (kappa and its interval, disagreements, settled verdicts), better rules from disagreements, checking an LLM judge against settled labels with a held-out part, and export into a golden dataset. An agent never stores its own opinion as a human label.
- `futureagi-red-team`: attack your own agent before others do. Threat list from its real tools and data, attack rows with benign twins, a standard-library runner that grades tool calls and planted secrets instead of the agent's words, attack scenarios on the platform, measuring a guardrail, and a regression set with an exit code for CI. It records that `agent-learn redteam` and `promote-to-regression` (0.3.9) do not test your agent.
- `futureagi-epoch-auto-fix`: turn failures into a tested fix. It picks the failing cases, makes scenarios with evidence imports, launches an Epoch or submits your own fix from the coding-agent brief, reads the verdict (including what is hidden from MCP, CLI and SDK callers), and ships it as a pull request. Corrections to the docs: 6 failing cases are rarely enough for "Verified", the SDK quickstart's launch is refused on a default agent, and `fagi epoch run` 0.3.1 leaves out an agent's locked files.
- `futureagi-skills-registry`: release agent skills with the Future AGI skills library. Publish from git with a script that keeps version and commit linked, compare versions, test against production, move labels or ask for a release, prove which agents load which version and why some do not, find stale skills, and roll back.
- `futureagi-coding-agent-audit`: audits the sessions of Claude Code and Codex on the user's machine with a read-only script that prints names and counts, or uses Future AGI traces for Cursor, Gemini CLI and teams. It finds repeated failures, blocked commands, wasted tokens, slow tools and unused or harmful skills and MCP servers, makes one change at a time in the repository, a setting, a skill or a rule file, and tests it before and after.
- `futureagi-mcp-testing`: test an MCP server or tool list with real coding agents. It ships scripts that check a tool list for free, write labelled requests, run them headless in Claude Code and Codex against a stand-in or a seeded copy of the data, score first choice, success, tokens, errors and unwanted writes, compare two versions, and gate CI. Includes a tiny example server with a defective and a repaired tool list.

Changes to the older skills:

- All descriptions are shorter: at most 260 characters, about 5,000 for all 19 skills. The validator enforces both limits.
- Each task skill has an "Another job?" line that names the neighbour to load instead. Claude Code often shows skill names only (see the README), so a wrong first choice has to correct itself.
- `futureagi-simulate` hands red-teaming to `futureagi-red-team`; `futureagi-investigate` hands alerts and dashboards to `futureagi-monitoring`; `futureagi-evals` hands label work to `futureagi-human-review`.
- `futureagi-tracing`: the coding-agents reference is rewritten for `@traceai/agents` 0.1.0.
- Tracing texts and tests follow the packages of 1 January 2027 (`fi-instrumentation-otel` 1.5.3, `traceAI-anthropic` 0.1.15, `traceAI-openai` 0.1.17, `traceAI-langchain` 0.2.5, `traceAI-livekit` 0.2.2, `traceAI-pipecat` 0.1.4), and name the older versions that still have a gap:
  - Every Anthropic Messages call leaves a complete span from 0.1.15 on, also `messages.stream()`, `messages.parse()` and `beta.messages`. The workaround with the SDK's own spans is for 0.1.14 and older only.
  - The context helpers keep session and user on generators from 1.5.3 on, the span decorators work on generators from 1.3.2 on, and the banner of `register()` goes to stderr from 1.5.3 on.
  - `register()` doesn't flush on SIGTERM since 1.2.2: servers call `shutdown()` in their own hook.
  - A streamed call that the app leaves early gets its span when the stream is closed.
  - The hide settings also cover spans that traceAI didn't write, from 1.5.3 on. The replacement of personal data and API keys doesn't, except on LiveKit's and Pipecat's mapped spans.
  - The table of Python instrumentors says that it holds the common packages, and where to find the others.
  - TypeScript, checked against `@traceai/fi-core` 1.4.3: `register()` installs the context manager, session and user reach `@traceai/openai` spans, `FI_TRACES_URL` works, and `openai` 6 and 7 are traced.
  - Self-hosted: `FI_TRACES_URL` in place of an explicit `HTTPSpanExporter`, which sends no keys to such an address since 1.5.1.
  - `traceAI-a2a` and `traceAI-minimax` are on PyPI now.
- `futureagi-voice`: what the new LiveKit and Pipecat packages change for the transcript and for the voice checker.
- `futureagi-simulate`: provider keys and secrets go in through the app or the shell, not through the arguments of a tool call.
- All skills: `futureagi` and `agent-learning-kit` overwrite each other's files only up to `agent-learning-kit` 0.3.8.
- `futureagi-agent-improvement`: the config keys of all six optimizers, `protegi` and `promptwizard` included.
- `futureagi-coding-agent-audit`: the platform bug that drops model and tool spans on v1.68.3 is fixed in the code after that release.
- `install.sh` leaves links and folders alone that it did not make, stops on an unknown `--skill`, and makes a relative `.claude/skills` link.
- The validator checks MCP tool names against a committed list, and `evals/run_triggers.py` measures routing with real Claude Code runs, also whether a wrong first choice hands over (`--follow`).

## 0.1.2 (2026-12-02)

- `futureagi-simulate`: the platform flow over MCP uses the versioned agent and environment tools. Platform agents build directly with `preflight_environment_build` and `create_environment_build`; code agents go through `scan_agent_source`, `connect_agent`, `change_agent_version` and `get_build_preflight`; runs use `run_environment`, `list_run_calls` and `get_run_analytics`. The retired scenario, run-test and execution tools are gone from every skill.
- `futureagi-simulate`: the flow reuses an agent's built environment, sends `env_values` when connecting a code agent, retries failed checks and builds, and reads runs by `test_execution_id` and `run_test_id`.
- The MCP server note says about 218 tools in 16 groups, adding `skills` and `epoch`.

## 0.1.1 (2026-10-30)

Corrections from an independent source-level verification pass: 39 findings, each confirmed by a second reviewer against the shipped packages and platform source.

- **tracing**:
  - `TraceConfig` and context helpers don't reach raw-tracer integrations (Pydantic AI, AutoGen, vector stores).
  - The helper decorators lose context on `async def`.
  - `LangGraphInstrumentor` is a no-op.
  - The Fireworks and vLLM instrumentors patch OpenAI clients only.
  - Agno and BeeAI need their extras.
  - Pipecat needs `enable_tracing=True`.
  - Vector-store spans aren't retriever spans.
  - OTLP gzip is HTTP-only, and the project can also come from an `X-Project-Name` header.
- **evals**:
  - The LLM engine needs `prompt=`.
  - A batch shares one engine.
  - `contains_valid_link` uses the network.
  - `failed_only` retries only errored experiment cells.
  - Eval tags run server-side and only for EXPERIMENT projects.
  - The `evaluate_pipeline` example is now valid Python.
  - `agent-learn baseline`/`compare` usage is fixed.
- **agent-improvement**:
  - The baseline step replays the current agent before scoring.
  - Optimizer config keys and run statuses match the API.
- **gateway**:
  - Protect flash-mode result shapes, and its unusable list input.
  - Streaming post-stage guardrails.
  - `GatewayConfig` cache and timeout fields still work.
  - `x-agentcc-complexity-override` isn't honored.
  - Guardrail-header attribution is fixed.
- **simulate**: corrected `init`/`run` paths and the `replay`/`shrink` semantics.
- **prompts**: MCP prompt tools handle metadata only; versions and labels go through the SDK.
- **shared**:
  - Self-hosted processes keep `FI_BASE_URL` on the API origin (Protect ignores `fi_base_url=`) and give the tracer an explicit `HTTPSpanExporter` endpoint.
  - Docs source paths may be `<path>.mdx` or `<path>/index.mdx`.
- New regression checks in `tests/` for the testable corrections.

## 0.1.0 (2026-10-30)

First release.

- Skills: `futureagi` (hub), `futureagi-tracing`, `futureagi-evals`, `futureagi-investigate`, `futureagi-agent-improvement`, `futureagi-simulate`, `futureagi-prompts`, `futureagi-gateway`, `migrate-to-futureagi`.
- Checked against `agent-learning-kit` 0.3.4, `fi-instrumentation-otel` 1.1.0, `traceAI-*` (Oct 2026), `futureagi` 0.6.13, `@future-agi/sdk` 0.1.2, `agentcc` 1.0.0, `@agentcc/client` 1.0.0, and the hosted MCP catalog (107 tools, 14 groups).
- Plugin packaging for Claude Code (marketplace), Codex and Cursor, with the hosted MCP server bundled.
- `scripts/validate.py`, `scripts/sync_shared.py`, smoke tests and CI.
