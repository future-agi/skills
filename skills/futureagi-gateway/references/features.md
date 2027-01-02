---
name: futureagi-gateway-features
description: Configure gateway routing, fallbacks, caching, budgets, rate limits, virtual keys, MCP/A2A, sessions and logs - and which request/response headers the gateway really honors.
---

# Gateway features

Configure features in the dashboard (Agent Command Center) or on virtual keys. Per-request headers are for request-scoped hints only.

| Feature | Where to configure it | Docs |
| --- | --- | --- |
| Routing strategy, fallbacks, retries | Dashboard → Routing and Fallbacks; `model_fallbacks` in self-hosted `config.yaml` | https://docs.futureagi.com/docs/command-center/features/routing |
| Response cache | **Self-hosted only.** It is off on `gateway.futureagi.com`, and the dashboard switch doesn't turn it on (release 1.68.3; the docs don't say so). Self-hosted needs `cache.enabled` in `config.yaml` and Dashboard → Caching | https://docs.futureagi.com/docs/command-center/features/caching |
| Rate limits and budgets | Dashboard → Rate Limits / Budgets; per-key limits and credits on virtual keys | https://docs.futureagi.com/docs/command-center/features/rate-limiting |
| Virtual keys | Settings → API Keys. Use one key per app or tenant so limits and costs are attributed separately | https://docs.futureagi.com/docs/command-center/concepts/virtual-keys |
| Guardrails | Gateway → Guardrails → Rules. See [protect.md](protect.md) | https://docs.futureagi.com/docs/command-center/features/guardrails |
| Cost tracking | Automatic. Each response carries the cost header below | https://docs.futureagi.com/docs/command-center/features/cost-tracking |
| Shadow experiments | Send a copy of traffic to a candidate model | https://docs.futureagi.com/docs/command-center/features/shadow-experiments |
| MCP gateway | `POST`/`GET https://gateway.futureagi.com/mcp` with the gateway key; register servers under Gateway → MCP Tools | https://docs.futureagi.com/docs/command-center/features/mcp-a2a |
| A2A | `/.well-known/agent.json` and `/a2a` | same page |
| Logs, sessions, analytics | Agent Command Center → Logs / Sessions; MCP `list_gateway_request_logs` (with `session_id` for one session), `list_gateway_sessions`, `get_gateway_analytics` | https://docs.futureagi.com/docs/command-center/features/observability |

## Request headers the gateway reads

These are confirmed in the gateway source (release 1.68.3, December 2026):

| Header | Effect |
| --- | --- |
| `x-agentcc-session-id` | Groups requests into a session. `metadata.session_id` in the body also works |
| `x-agentcc-metadata` | A JSON object of request metadata, which you can filter on in logs |
| `x-agentcc-trace-id` | Correlates the request with your own trace |
| `x-agentcc-cache-ttl` (seconds), `x-agentcc-cache-namespace`, `x-agentcc-cache-force-refresh: true`, `Cache-Control: no-store` | Per-request cache control, where the cache is on (self-hosted) |
| `x-agentcc-provider-lock` | Pins the request to one provider and skips routing |
| `x-agentcc-timeout` (Go duration such as `30s`), `x-agentcc-request-timeout` (ms) | Timeouts |
| `X-Guardrail-Policy: log-only \| disabled \| strict` | Per-request guardrail mode. Works only when the key has `allow_policy_override` |

**Read since release 1.68.0, ignored without a word by older self-hosted gateways** (checked in the 1.68.3 source):

- `x-agentcc-config`, the JSON that SDK `GatewayConfig` sends. `cache` (`ttl`, `namespace`, `force_refresh`), `retry`, `fallback` and `mirror` are applied. `load_balance`, `guardrails`, `routing` and `connect`/`read`/`write` timeouts are not. The response header `x-agentcc-config-ignored` names what was skipped. More than 4 retries is a 400.
- `x-agentcc-property-<name>`, `x-agentcc-session-name` and `x-agentcc-session-path` become request metadata. `x-agentcc-user-id` is the user for per-user budgets and limits.
- `x-agentcc-complexity-override` picks the tier only when the organization has its own complexity routing.
- `x-agentcc-guardrail-policy` is an alias of `X-Guardrail-Policy`: it takes a mode, not policy IDs. The Python SDK's `GuardrailConfig(input_guardrails=[...])` puts policy IDs in it. That selects no guardrail, and where the gateway has rules in its config file the request fails with 403 or 400.

## Response headers worth reading

`x-agentcc-request-id`, `x-agentcc-trace-id`, `x-agentcc-provider`, `x-agentcc-model-used`, `x-agentcc-latency-ms`, `x-agentcc-cost`, `x-agentcc-cache`, `x-agentcc-fallback-used`, `x-agentcc-routing-strategy`, `x-agentcc-guardrail-triggered` and `x-agentcc-timeout-ms`. Quote the request ID in any bug report.

## Rollout advice

- Turn on fallbacks before you move critical traffic: give each model a second provider.
- Caching (self-hosted): exact match only, with a short TTL, on calls that repeat word for word. The "semantic" tier doesn't match by meaning, although the docs say so: up to 1.68.3 "turn **on** two-factor login" can return the answer for "turn **off**". The user isn't part of the cache key, so send `x-agentcc-cache-namespace` when answers differ per user. On the hosted gateway, cache in the app. To judge whether a cache pays, use the `futureagi-reduce-cost` skill.
- Set the budget on the virtual key, not the org, so one runaway app can't burn everyone's credits.
- Errors and troubleshooting: https://docs.futureagi.com/docs/command-center/guides/errors
