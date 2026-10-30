---
name: futureagi-gateway-clients
description: Point each LLM client at the Agent Command Center gateway - base URL rule, keys, model naming, per-client recipes, self-hosted URLs.
---

# Gateway client recipes

Cloud host: `https://gateway.futureagi.com`. Auth: `Authorization: Bearer $AGENTCC_API_KEY`; the gateway also accepts `x-api-key`. Endpoints: `/v1/chat/completions`, `/v1/responses`, `/v1/models`, native Anthropic `/v1/messages`, and Gemini `/v1beta/models/{model}:generateContent`. Embeddings, files, batch and media endpoints are documented under the API reference. Docs: https://docs.futureagi.com/docs/command-center/quickstart and https://docs.futureagi.com/docs/command-center/api/endpoints.

## The base URL rule

- **Clients that append `/chat/completions` themselves**, meaning the OpenAI SDKs, LiteLLM, LangChain `ChatOpenAI`, `@ai-sdk/openai`, `@agentcc/vercel` and plain HTTP, get `https://gateway.futureagi.com/v1`.
- **Future AGI's own clients**, `agentcc` (Python) and `@agentcc/client` / `ChatAgentCC` (TS), get `https://gateway.futureagi.com`. They hard-code `/v1/...`, so passing `/v1` produces `/v1/v1/...` and a 404. Several docs pages and READMEs show `/v1` here, and they're wrong.

## Recipes

**OpenAI SDK** (Python and JS have the same shape). This is usually the whole change:

```python
client = OpenAI(base_url=os.environ.get("AGENTCC_BASE_URL", "https://gateway.futureagi.com/v1"),
                api_key=os.environ["AGENTCC_API_KEY"])
```

**LiteLLM**: `litellm.completion(model="openai/gpt-4o-mini", api_base="https://gateway.futureagi.com/v1", api_key=...)`. The `openai/` prefix tells LiteLLM to use the OpenAI wire format; the gateway then resolves the model.

**LangChain (Python)**: there's no dedicated wrapper. Use `ChatOpenAI(base_url="https://gateway.futureagi.com/v1", api_key=..., model=...)`.

**LangChain (TS)**: `ChatAgentCC` from `@agentcc/langchain` wraps `@agentcc/client`, so give it the bare host. `ChatOpenAI` with `configuration.baseURL` set to `.../v1` also works.

**Vercel AI SDK**: `createAgentCC({ apiKey, baseURL: "https://gateway.futureagi.com/v1" })` from `@agentcc/vercel`, then `model: agentcc("gpt-4o")`. Always pass `baseURL`, because its built-in default host is wrong. `createOpenAI({ baseURL: ".../v1", apiKey })` from `@ai-sdk/openai` works too.

**`agentcc` SDK** (`pip install agentcc`, 1.0.0; npm `@agentcc/client` 1.0.0):

```python
from agentcc import AgentCC
client = AgentCC(api_key=os.environ["AGENTCC_API_KEY"], base_url="https://gateway.futureagi.com")
resp = client.chat.completions.create(model="gpt-4o-mini", messages=[...])
resp.agentcc.provider, resp.agentcc.cost, resp.agentcc.cache_status  # gateway metadata
```

Both `AGENTCC_API_KEY` and `AGENTCC_BASE_URL` are required if you don't pass them, and the client raises an error when they're missing. Ignore the SDK's reported `__version__`, which says 0.1.0. `@agentcc/client` falls back to `http://localhost:8090` when no `baseUrl` is given.

**Anthropic SDK**: the gateway serves `/v1/messages` and accepts `x-api-key`, so `Anthropic(base_url="https://gateway.futureagi.com", api_key=<gateway key>)` should work. This isn't documented, so verify it with one request before you rely on it.

**curl**:

```bash
curl https://gateway.futureagi.com/v1/chat/completions \
  -H "Authorization: Bearer $AGENTCC_API_KEY" -H "Content-Type: application/json" \
  -d '{"model":"gpt-4o-mini","messages":[{"role":"user","content":"ping"}]}' -i
```

## Model names

The gateway resolves a model in this order:

1. The org's model map.
2. Routing or exact `modelMap` entries.
3. A `provider/model` prefix (`openai/gpt-4o`, `anthropic/claude-sonnet-4-6`, `vertex_ai/gemini-2.5-flash`).
4. The single configured provider, if there's only one.

Otherwise it returns `model_not_found`. Keep the app's existing model strings when they resolve, and use the `provider/model` form when several providers are configured. `GET /v1/models` lists the available models.

## Self-hosted gateway

- Inside a Future AGI self-host install, the gateway runs on `:8090`. Standalone, it defaults to `:8080`.
- Only `key_type: "internal"` keys can use providers defined in the gateway's `config.yaml`, and their traffic isn't sent to the Future AGI app.
- Docs: https://docs.futureagi.com/docs/command-center/deployment/self-hosted

## Tracing gateway calls

- Gateway requests show up under **Agent Command Center → Logs and Sessions**. Use MCP `list_gateway_request_logs`, `list_gateway_sessions` and `get_gateway_analytics`.
- If the app is also instrumented with traceAI, keep its instrumentors; the client spans still describe the app's side of each call.
- Pass `x-agentcc-trace-id` and `x-agentcc-session-id` to correlate the two.
