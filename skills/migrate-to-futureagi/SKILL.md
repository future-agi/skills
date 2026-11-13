---
name: migrate-to-futureagi
description: Migrate an LLM app from another observability or eval platform (Langfuse, LangSmith, Braintrust, Arize/Phoenix, Raindrop, Helicone, OpenLLMetry) to Future AGI - scope the move, cut live tracing over without losing data, bring historical traces, datasets, prompts and evaluators across, and verify parity before decommissioning. Use when the user wants to switch to, move to, or evaluate replacing their current platform with Future AGI.
---

# Migrate to Future AGI

You run the migration as a project. Interview for scope, cut live tracing over first (so no new data is lost), then move history and assets, prove parity, and only then decommission the old platform.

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

- concept mapping and the supported path for each source platform (Langfuse, LangSmith, Braintrust, Arize/Phoenix, Raindrop, Helicone, OpenLLMetry): [references/source-platforms.md](references/source-platforms.md)
- moving historical traces, datasets, prompts and evaluators, and proving parity: [references/assets-and-parity.md](references/assets-and-parity.md)
- credentials, MCP/SDK/REST access, packages, docs access: [references/platform.md](references/platform.md)

## 1. Scope it (interview, then confirm in writing)

Inspect the repo first: the old SDK's imports, environment variables, the prompts it fetches, and the eval or CI code that uses it. Then ask only what the code can't tell you:

- **What has to move?** Live tracing; historical traces (how far back, and does anyone actually look at them?); datasets; prompts; evaluators or scorers; annotation queues and labels; dashboards and alerts.
- **Constraints**: cut-over deadline, data residency or self-hosting, PII rules, and who must sign off.
- **Parallel run**: can both platforms receive data for a while? (Recommended: 1 to 2 weeks.)

Write the scope as a checklist with the supported path per item (from [references/source-platforms.md](references/source-platforms.md)), say clearly where Future AGI has no automated path, and get explicit confirmation before you change anything.

## 2. Cut live tracing over first

New data is the most valuable data, so move it first.

1. Instrument with traceAI (the `futureagi-tracing` skill). Where the old platform speaks OTLP (LangSmith OTel mode, OpenLLMetry, OpenInference), you can point its exporter at Future AGI as a bridge, then replace it with traceAI instrumentors for full fidelity.
2. **Dual-write during the parallel run** where you can: keep the old exporter and add Future AGI, with the Future AGI keys passed to its own exporter, never through `OTEL_EXPORTER_OTLP_*HEADERS` (the old exporter would send them to the old vendor). For Langfuse, the platform's import connection keeps syncing new Langfuse traces until you switch the SDK.
3. Map the old platform's attributes onto Future AGI's: session, user, tags, metadata and prompt version. Dashboards and evals filter on these, so keep the **same names and values** the team already uses.
4. Verify with the tracing skill's audit loop. Compare a day of request counts between the two platforms; they should match within sampling.

## 3. Move assets

Datasets, prompts, evaluators and history follow [references/assets-and-parity.md](references/assets-and-parity.md). Order: datasets, then prompts, then evaluators (they need datasets to recalibrate), then history last. Most teams need much less history than they first ask for.

## 4. Prove parity, then decommission

Parity is a checklist, not a feeling. Check request counts, error rates, token and cost totals for the same window, the same eval scores on the same dataset (within judge noise), prompts that render identically, and alerts that fire on a test condition. Only after the user signs off: remove the old SDK and its environment variables, delete the dual-write exporters, and archive the export files. Never delete data on the old platform yourself.

## Rules

- **Don't promise what doesn't exist.** Prompts and evaluators have no automated import from any platform, and historical import is automated only for Langfuse. Say so, and offer the scripted path.
- **Preserve identifiers.** Keep session IDs, user IDs and dataset row IDs, so links and joins survive the move.
- **Recalibrate judges.** An LLM judge ported from another platform is a new instrument. Re-check it against labels before trusting its trend (the `futureagi-evals` skill).
- **One project per environment.** Mirror the old platform's project and environment split, and don't merge prod and staging traffic.
