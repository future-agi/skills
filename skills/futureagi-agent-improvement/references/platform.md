---
name: futureagi-platform
description: Shared Future AGI mechanics for every skill in this repo - credentials, the three access planes (MCP, SDK, REST), current packages, docs access, and self-hosted targets.
---

# Future AGI platform mechanics

This file is identical in every skill (synced from `shared/platform.md`). Product behavior changes, so re-check anything here against the installed package or the live docs before relying on it.

## Credentials and targets

| Variable | Purpose | Default |
| --- | --- | --- |
| `FI_API_KEY` | API key, from https://app.futureagi.com/dashboard/keys | none |
| `FI_SECRET_KEY` | Secret key, from the same page | none |
| `FI_BASE_URL` | API origin; set it only for self-hosted instances | `https://api.futureagi.com` |

- Every SDK reads these from the environment. Load `.env` **before** importing or initializing Future AGI code.
- The REST API takes `X-Api-Key` and `X-Secret-Key` headers. The published OpenAPI file says bearer auth, but the API and every SDK use the two headers.
- Hosts: app `https://app.futureagi.com`, API `https://api.futureagi.com`, gateway `https://gateway.futureagi.com`, docs `https://docs.futureagi.com`.
- If keys are missing, ask the user to add them to their shell or `.env` and say where to find them. If they don't have an account, sign-up is at https://app.futureagi.com.

## Three ways in, in order of preference

1. **MCP server**: `https://api.futureagi.com/mcp` (streamable HTTP, OAuth with dynamic client registration, so no API key is needed). OAuth starts on the first tool call; until then clients show it as needing authentication. Call `whoami` first. Newer servers list only the common tools and add `search_tools`, `run_read_tool` and `run_write_tool` for the rest: **a tool that this skill names but your list lacks is one `search_tools` call away**, so search before you say that something is missing. Older servers list every tool and have no `search_tools`. A tool found by neither usually means a scope that wasn't granted. Don't confuse it with `https://gateway.futureagi.com/mcp`, which is the gateway's MCP proxy for *your* tools.
2. **SDKs**: see the package map below.
3. **REST API**: `https://api.futureagi.com`, documented at https://docs.futureagi.com/docs/api. A partial OpenAPI spec is at https://docs.futureagi.com/openapi.json.

MCP mechanics that trip agents up:

- `filters`, `sort_params` and `attribute_keys` on trace, span and session tools are **JSON-encoded strings**, not objects.
- **Page with `cursor`**: send `next_cursor` of the last answer with the same other inputs, and go on while `has_more` is true, also after a short or empty page. If the tool's schema has `cursor_mode` (older servers), send `true` from the first page. `page_number` starts at 0, never goes together with `cursor`, and on newer servers works only with `sort_params`. A 422 with `page_depth_exceeded` means you should narrow the time window rather than page deeper.
- `total_rows` can be a lower bound. For an exact count use `run_sql`. On a server without it, send `allow_sampled: false` if the tool's schema has that input.
- Send only inputs that the tool's schema on this server has. Older and newer servers differ, and the schema wins over this file.
- `sampling_rate` on `create_eval_task` is a percentage from 1 to 100, not a fraction.
- Answers have a size limit. If one has `_mcp.truncated`, it is incomplete: follow `_mcp.message` and use `_mcp.retry_arguments`. An older server refuses instead (`HTTP_413`): ask for a smaller page (`page_size`, `limit`, `rep_limit: 3`).
- Never count by paging. Totals, shares and percentiles come from `run_sql` or `query_dashboard_metrics`.
- Path IDs are UUIDs from a list tool, not names.
- Tools marked `openWorldHint` (for example `run_dataset_evals`, `run_environment`, `run_prompt`) spend credits or call providers. `run_write_tool` can do anything a write tool can, so the same approval rules apply to it.

## Packages (checked January 2027)

| Need | Install | Import |
| --- | --- | --- |
| Tracing core (Python) | `fi-instrumentation-otel` | `fi_instrumentation` |
| Framework auto-instrumentation | `traceAI-<framework>` (e.g. `traceAI-openai`) | `traceai_<framework>` |
| Evals, Protect, simulate, optimize, red-team | `agent-learning-kit` (CLI `agent-learn`) | `fi.evals`, `fi.opt`, `fi.simulate`, `fi.alk` |
| Prompts, datasets, knowledge bases, annotation queues | `futureagi` | `fi.prompt`, `fi.datasets`, `fi.kb`, `fi.queues`, `fi.annotations` |
| Gateway client | `agentcc` | `agentcc` |

- **Retired**: `ai-evaluation`, `agent-opt` and `agent-simulate` were folded into `agent-learning-kit` under the same import names. Never install them.
- **Conflict**: `agent-learning-kit` up to 0.3.8 and `futureagi` both write `fi/__init__.py`, `fi/api/` and `fi/utils/`, so the one installed last overwrites the other. If that is `agent-learning-kit`, `import fi.prompt` fails with an `ImportError` (`TemplateAlreadyExists`). If it is `futureagi`, eval-template and ground-truth calls in `fi.evals` can fail with a missing `Routes` attribute. From 0.3.9 on the two share no files. Separate environments stay the safe choice. If one process truly needs both, use `agent-learning-kit` 0.3.9 or later. After an upgrade from an older one in a shared environment, run `pip install --force-reinstall --no-deps futureagi`, because the upgrade removes files that `futureagi` needs.
- Confirm what's installed with `pip show <dist>` and an import before writing code. If the installed package and the docs disagree, the installed package wins.

## Reading the docs

- Index: `https://docs.futureagi.com/llms.txt` lists about 800 pages by section. Find the page there first.
- Full dump: `https://docs.futureagi.com/llms-full.txt` is about 5 MB. Download it once and grep it; never load the whole file into context.
- Clean page source: pages serve HTML only (no `.md` variant). For the MDX source, fetch `https://raw.githubusercontent.com/future-agi/docs/main/src/pages/docs/<path>.mdx`, where `<path>` is the URL path after `/docs/`. If that 404s, try `<path>/index.mdx`, which is how most section roots are stored (`self-hosting.mdx` isn't).
- Docs that pre-date the package consolidation still say `pip install ai-evaluation` / `agent-opt` / `agent-simulate`. The code samples under those lines usually still work after you swap in `agent-learning-kit`.

## Self-hosted instances

Future AGI is open source (Apache 2.0) and self-hostable: https://docs.futureagi.com/docs/self-hosting. A default install exposes the UI on `:3000`, the API on `:8000`, the OTLP collector on `:4318` (bound to localhost) and the gateway on `:8090`. Keys are created in the instance's own UI under **Keys**.

- **Tracing** (traceAI, raw OTLP): send to the collector. The docs set `FI_BASE_URL=http://localhost:4318`; for other machines, put a reverse proxy in front of it and use the `FI_COLLECTOR_PUBLIC_URL` the UI shows.
- **API clients** (evals, Protect, prompts, datasets, MCP at `<api>/mcp`): use the API origin, `http://localhost:8000` by default.
- Both SDK families read `FI_BASE_URL`. When one process both traces and calls the API on a self-hosted instance:
  - Keep `FI_BASE_URL` on the **API origin**. Protect ignores its `fi_base_url=` argument, so the environment must be right for it.
  - Give the tracer its own address: `FI_TRACES_URL=http://<host>:4318` (`fi-instrumentation-otel` 1.5.0 or later). Don't pass `span_exporter=HTTPSpanExporter(endpoint=...)` instead: since 1.5.1 it sends no keys to an address that neither `FI_BASE_URL` nor `FI_TRACES_URL` names, so no trace arrives. Below 1.5.0 that exporter is the only way, and it does send them.
  - Since 1.5.2 `register()` refuses to send keys over plain `http://`, except to localhost and, since 1.5.3, to private addresses. Use `https://` for any other host.
- Some features are licensed, not open source, and need `EE_LICENSE_KEY`: Error Feed clustering, SSO/SAML, and the cluster RCA agent. Embedding-based evals and knowledge bases need the `ml` profile. Check https://docs.futureagi.com/docs/self-hosting/configuration/profiles before promising a feature.

## Linking

Link every object you create or cite. Use URLs from tool and API responses when they include them; otherwise give the app section (for example Observe at https://app.futureagi.com/dashboard/observe) plus the object's name and ID. Don't guess deep-link formats.
