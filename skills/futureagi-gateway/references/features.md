---
name: futureagi-gateway-features
description: Configure gateway routing, fallbacks, caching, budgets, rate limits, virtual keys, MCP/A2A, sessions and logs - and which request/response headers the gateway really honors.
---

# Gateway features

Configure features in the dashboard (Agent Command Center) or on virtual keys. Per-request headers are for request-scoped hints only.

| Feature | Where to configure it | Docs |
| --- | --- | --- |
| Routing strategy, fallbacks, retries | Dashboard → Routing and Fallbacks; `model_fallbacks` in self-hosted `config.yaml` | https://docs.futureagi.com/docs/command-center/features/routing |
| Caching (exact and semantic) | Dashboard → Caching, plus the per-request cache headers below | https://docs.futureagi.com/docs/command-center/features/caching |
| Rate limits and budgets | Dashboard → Rate Limits / Budgets; per-key limits and credits on virtual keys | https://docs.futureagi.com/docs/command-center/features/rate-limiting |
| Virtual keys | Settings → API Keys. Use one key per app or tenant so limits and costs are attributed separately | https://docs.futureagi.com/docs/command-center/concepts/virtual-keys |
| Guardrails | Gateway → Guardrails → Rules. See [protect.md](protect.md) | https://docs.futureagi.com/docs/command-center/features/guardrails |
| Cost tracking | Automatic. Each response carries the cost header below | https://docs.futureagi.com/docs/command-center/features/cost-tracking |
| Shadow experiments | Send a copy of traffic to a candidate model | https://docs.futureagi.com/docs/command-center/features/shadow-experiments |
| MCP gateway | `POST`/`GET https://gateway.futureagi.com/mcp` with the gateway key; register servers under Gateway → MCP Tools | https://docs.futureagi.com/docs/command-center/features/mcp-a2a |
| A2A | `/.well-known/agent.json` and `/a2a` | same page |
| Logs, sessions, analytics | Agent Command Center → Logs / Sessions; MCP `list_gateway_request_logs`, `list_gateway_sessions`, `list_gateway_session_requests`, `get_gateway_analytics` | https://docs.futureagi.com/docs/command-center/features/observability |

## Request headers the gateway reads

These are confirmed in the gateway source (October 2026):

| Header | Effect |
| --- | --- |
| `x-agentcc-session-id` | Groups requests into a session. `metadata.session_id` in the body also works |
| `x-agentcc-metadata` | A JSON object of request metadata, which you can filter on in logs |
| `x-agentcc-trace-id` | Correlates the request with your own trace |
| `x-agentcc-cache-ttl` (seconds), `x-agentcc-cache-namespace`, `x-agentcc-cache-force-refresh: true`, `Cache-Control: no-store` | Per-request cache control |
| `x-agentcc-provider-lock` | Pins the request to one provider and skips routing |
| `x-agentcc-timeout` (Go duration such as `30s`), `x-agentcc-request-timeout` (ms) | Timeouts |
| `X-Guardrail-Policy: log-only \| disabled \| strict` | Per-request guardrail mode. Works only when the key has `allow_policy_override` |

**Ignored, although some docs list them:**

- `x-agentcc-config`. So routing, fallback and retry settings in SDK `GatewayConfig` do nothing. Its cache and timeout fields still work, because they're also sent as the separate headers above.
- `x-agentcc-complexity-override`. It's recorded in metadata, but tier selection doesn't use it.
- `x-agentcc-user-id`, `x-agentcc-property-*`, `x-agentcc-session-name` and `x-agentcc-session-path`.
- `x-agentcc-guardrail-policy`. The SDKs' `GatewayConfig.guardrails` and `@agentcc/vercel`'s `guardrailPolicy` send it, so those options silently do nothing. The 400/403 checks belong to `X-Guardrail-Policy`.

## Response headers worth reading

`x-agentcc-request-id`, `x-agentcc-trace-id`, `x-agentcc-provider`, `x-agentcc-model-used`, `x-agentcc-latency-ms`, `x-agentcc-cost`, `x-agentcc-cache`, `x-agentcc-fallback-used`, `x-agentcc-routing-strategy`, `x-agentcc-guardrail-triggered` and `x-agentcc-timeout-ms`. Quote the request ID in any bug report.

## Rollout advice

- Turn on fallbacks before you move critical traffic: give each model a second provider.
- Start caching with exact match and a short TTL on idempotent calls (classification, extraction). Skip caching for conversational turns unless the cache key includes the conversation.
- Set the budget on the virtual key, not the org, so one runaway app can't burn everyone's credits.
- Errors and troubleshooting: https://docs.futureagi.com/docs/command-center/guides/errors
