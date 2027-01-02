---
name: futureagi-investigate
description: Find out why a production LLM app or agent misbehaves, from Future AGI traces, sessions and errors. Use for why it failed, what changed, what caused a cost or latency spike and who drives it, to triage errors, debug a bad answer or read conversations.
---

# Future AGI investigation

You find out what's going wrong, how widespread it is, why it happens, and what to change. Everything here is read-only unless the user asks for a change. Write tools (tags, annotations, eval tasks) come after a diagnosis, and only with approval.

**Another job?** Load that skill instead, if it is installed - a count, rate, ranking or before/after number: `futureagi-sql-analytics`; what went wrong in a phone call: `futureagi-voice`; an automatic fix by the platform: `futureagi-epoch-auto-fix`.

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

- the investigation tools by tier, their parameters, and response-size traps: [references/mcp-tools.md](references/mcp-tools.md)
- building a failure taxonomy from traces when no error feed exists or it misses the problem (open coding, clustering, labeling): [references/failure-analysis.md](references/failure-analysis.md)
- credentials, MCP/SDK/REST access, packages, docs access: [references/platform.md](references/platform.md)

## Principles

- **Scope first.** Every read is scoped to one project. Resolve the project once (`list_projects`), keep it for the whole investigation, and ask if more than one could apply.
- **Discover before filtering.** See which span names, attributes and metrics exist (`list_trace_properties`, `list_dashboard_metrics`) before you build filters. Don't guess attribute keys.
- **Count before concluding.** Three bad traces are an anecdote. Quantify with `run_sql` (the `futureagi-sql-analytics` skill), `query_dashboard_metrics` or error-cluster counts over an explicit window, and compare with the window before it.
- **Several angles.** Cross-check error clusters against traces, sessions, users, model and prompt version, and the deploy timeline. The cause usually shows up in the dimension where failing traces differ from passing ones.
- **Cite the evidence.** For every claim, name the trace or span IDs, the window, and the counts.

## The investigation loop

### 1. Orient: what needs attention?

If the user gave an ID (trace, session, cluster, alert), start there and skip the broad sweep. Otherwise:

1. Call `list_error_clusters` for the project, filtered to `status: "escalating"` or `"for_review"` and sorted by `error_count` or `severity`, with `time_range_days` set. Clusters come from the scanner or from evals (`source`), and each has a severity, a status, and a **fix layer** (the part of the system the fix belongs in).
2. Call `list_fired_alerts` for rules that fired. An open entry can be long over, and it doesn't prove that anyone got the message.
3. Call `query_dashboard_metrics` for the headline trend: error rate, latency, cost and eval scores over the last 7 to 30 days at day granularity. Look for step changes.

If the error feed is empty, check whether it's turned on (it's a licensed feature on self-hosted) and fall back to [references/failure-analysis.md](references/failure-analysis.md).

### 2. Investigate: what actually happens?

- `get_error_cluster_overview` with `rep_limit: 3` gives the pattern summary (what separates failing traces from the passing baseline), daily counts, and representative traces. If it's too large, use `list_error_cluster_traces`.
- `get_trace` opens one trace, with shortened texts. Then `get_trace_error_analysis` gives the recorded per-trace analysis.
- `get_span` gives full span input and output. In OpenTelemetry traces the content usually sits on child `llm` or `tool` spans, not the root.
- `get_session` reads the whole conversation when the failure builds up over turns.

Read 3 to 5 failing examples end to end before forming a hypothesis. Quote the exact turn or span where things went wrong.

### 3. Understand: why, and how widespread?

- Size it: affected traces, sessions and users in the window, against total traffic.
- Time it: when did it start? Line it up with deploys, prompt version changes, model changes, and provider incidents.
- Localize it: break the metric down by model, prompt version, route, tool, customer segment and language (`breakdowns` on `query_dashboard_metrics`). A cause that lives in one slice points to its own fix.
- Rule out the measurement: if an eval score dropped, check whether the evaluator, its mapping, or the sampled spans changed before blaming the app.

### 4. Diagnose and propose a fix

State the root cause, the severity (users affected × harm), and the fix layer: prompt, tool schema or description, retrieval or knowledge base, model or routing, application code, or evaluator. If retrieval is the suspect, read what the retriever returned for the failing question: when the right passage is in it, the fault is in the prompt or the model. Be concrete. Quote the prompt line to change, the tool description to sharpen, or the code path to guard. If the evidence doesn't support a single cause, say what would settle it.

### 5. Close the loop (with approval)

Offer the next actions that match the finding:

- Turn the failing traces into a regression dataset and an evaluator (the `futureagi-agent-improvement` skill).
- Add an online eval task plus an alert, so the failure is measured from now on (the `futureagi-monitoring` skill).
- If the finding is waste (loops, retries, long prompts), cut it with the `futureagi-reduce-cost` skill. If it is an attack that worked, keep it as a test with the `futureagi-red-team` skill.
- Triage the cluster in the error feed (acknowledge or resolve), or create a Linear issue: https://docs.futureagi.com/docs/error-feed/guides/create-linear-issue
- After the fix ships, compare the same metric over matching before and after windows.

## Answer format

Lead with the answer: what's wrong, how big it is, and why. Then give the evidence (counts, window, two or three linked example traces with the failing turn quoted), the fix, and how to confirm it worked. Use a small table or chart for trends when you have them.
