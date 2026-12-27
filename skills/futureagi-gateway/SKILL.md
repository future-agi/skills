---
name: futureagi-gateway
description: Route an app's LLM traffic through Future AGI's Agent Command Center gateway (OpenAI-compatible) and add runtime guardrails with gateway rules or the Protect SDK. Covers base URLs, keys, model names, fallbacks, caching, budgets, virtual keys, MCP/A2A, and request logs. Use when the user mentions Agent Command Center, agentcc, gateway.futureagi.com, an LLM gateway/proxy/router, provider failover, LLM spend limits or caching, guardrails, Protect, or blocking prompt injection, toxicity or PII at runtime.
---

# Future AGI gateway and guardrails

Agent Command Center is Future AGI's LLM gateway. Apps send OpenAI-format (or native Anthropic and Gemini) requests to it, and it handles provider routing, fallbacks, caching, budgets, guardrails and logging. Protect is the SDK-side guardrail for apps that don't route through the gateway. Your job is to put either one in front of the app's existing LLM calls **without changing what the app does**.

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

- per-client recipes (OpenAI, LiteLLM, LangChain, Vercel AI SDK, `agentcc`, Anthropic, curl), model naming, and self-hosted URLs: [references/clients.md](references/clients.md)
- routing, fallbacks, caching, budgets, virtual keys, MCP/A2A, sessions and logs, plus the request and response headers that actually work: [references/features.md](references/features.md)
- guardrails: gateway guardrail rules versus the Protect SDK, the Protect API, and its sharp edges: [references/protect.md](references/protect.md)
- credentials, MCP/SDK/REST access, packages, docs access: [references/platform.md](references/platform.md)

## Workflow

### 1. Find every LLM call site

Grep for client constructors and calls, for example `OpenAI(`, `AsyncOpenAI(`, `AzureOpenAI(`, `Anthropic(`, `ChatOpenAI(`, `createOpenAI(`, `litellm.completion`, `generateText(` and `new OpenAI(`. List each entry point you find (file, client, model, streaming or not) and confirm the scope with the user if there's more than one. Notice whether the app already uses another gateway (LiteLLM proxy, Portkey, OpenRouter, Helicone); if it does, you're replacing that base URL, not adding a layer.

### 2. Check prerequisites

- A gateway key (`sk-agentcc-...`), stored as `AGENTCC_API_KEY`. It's created in the dashboard under Settings → API Keys. Check that it's set by name only.
- At least one provider added under **Agent Command Center → Providers**. Without one, every request fails, whatever the key.
- For guardrails without the gateway: `FI_API_KEY` and `FI_SECRET_KEY` (Protect uses platform keys, not gateway keys).

### 3. Plan the smallest change and get approval

The usual plan touches only client construction: point `base_url` at the gateway, swap the key, and make both come from the environment (`AGENTCC_BASE_URL`, `AGENTCC_API_KEY`) so the change can be reversed. Don't wrap clients, add a new abstraction layer, or change prompts, streaming or response handling. Pick the base URL using the rule in [references/clients.md](references/clients.md). It's the most common bug:

| Client | Base URL |
| --- | --- |
| OpenAI SDKs, LiteLLM, LangChain `ChatOpenAI`, Vercel `@ai-sdk/openai`/`@agentcc/vercel`, curl | `https://gateway.futureagi.com/v1` |
| `agentcc` (Python) and `@agentcc/client` (TS), which add `/v1` themselves | `https://gateway.futureagi.com` |

### 4. Implement, then verify with a real request

Make one request through each changed path and check:

1. It succeeds, and the response headers include `x-agentcc-request-id`, `x-agentcc-provider` and `x-agentcc-model-used`.
2. The request appears in **Agent Command Center → Logs**. Check this yourself with MCP `list_gateway_request_logs` when it's connected.
3. Streaming still streams (chunks arrive progressively, not all at once).

If you get `model_not_found`, use the `provider/model` form or set up a model map. See [references/clients.md](references/clients.md).

### 5. Add features in the dashboard, not in headers

Routing strategies, fallbacks, retries, budgets, rate limits and guardrail rules are configured in the dashboard or on the virtual key. The gateway **ignores** the `x-agentcc-config` JSON header, so routing, fallback and retry settings in an SDK `GatewayConfig` have no effect. Its cache and timeout fields still work, because the SDK also sends them as separate headers. Use per-request headers only for session IDs, metadata, cache control, provider lock and timeouts. See [references/features.md](references/features.md).

### 6. Report

List the files changed, the base URL and model names used, the verification results (request IDs), and what the user should set up next (fallback chain, budget, guardrail rules).

## Gotchas

| Mistake | Fix |
| --- | --- |
| `AgentCC(base_url=".../v1")` | This calls `/v1/v1/chat/completions`. Use the bare host for `agentcc` and `@agentcc/client` |
| `npm install agentcc` | The unscoped npm `agentcc` belongs to a third party. Use `@agentcc/client` (and `@agentcc/vercel`, `@agentcc/langchain`) |
| Leaving out `baseURL` with `@agentcc/vercel` | Its default points at a dead host. Always pass `https://gateway.futureagi.com/v1` |
| `x-agentcc-guardrail-policy: <ids>` (from the headers docs) | The gateway ignores that header. It reads `X-Guardrail-Policy` (`log-only`, `disabled` or `strict`), which returns 403 unless the key allows overrides and 400 for other values. Usually leave it unset |
| Expecting a post-stage guardrail to stop a stream | It can only stop the remaining chunks, and only with `guardrails.streaming` enabled. Delivered text can't be recalled. Use pre-stage rules to block before generation |
| Using platform keys (`FI_*`) for the gateway, or gateway keys for Protect | They're different credentials |
