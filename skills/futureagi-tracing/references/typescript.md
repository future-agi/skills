---
name: futureagi-tracing-typescript
description: TypeScript/JavaScript traceAI setup - @traceai/fi-core register, instrumentation packages, and the caveats that silently lose context or spans (checked against @traceai/fi-core 1.4.3).
---

# TypeScript tracing setup

```bash
npm install @traceai/fi-core @traceai/openai @opentelemetry/instrumentation
```

```ts
import { register, ProjectType } from "@traceai/fi-core";
import { registerInstrumentations } from "@opentelemetry/instrumentation";
import { OpenAIInstrumentation } from "@traceai/openai";

const tracerProvider = register({ projectName: "support-bot-prod", projectType: ProjectType.OBSERVE });
registerInstrumentations({ tracerProvider, instrumentations: [new OpenAIInstrumentation()] });
```

## Differences from Python

| | TypeScript | Python |
| --- | --- | --- |
| Missing project name | throws `FI_PROJECT_NAME is not set` | falls back to a default |
| Global provider | `setGlobalTracerProvider: true` by default | `False` by default |
| Batching | `batch: false` by default | `batch=True` |
| Endpoint | `FI_TRACES_URL` (`@traceai/fi-core` 1.4.0 and later), then `FI_BASE_URL`, then `FI_COLLECTOR_ENDPOINT` (a full address, used as it is), then the cloud default. An `endpoint` option wins over all | `FI_TRACES_URL` (1.5.0 and later), then `FI_BASE_URL`, then the cloud default |
| Shutdown | no exit hook: `await tracerProvider.shutdown()` in scripts and serverless | flushes at a normal exit, not on SIGTERM |
| Span kind key | `fi.span.kind` | `gen_ai.span.kind` |
| Prompt template attributes | `llm.prompt_template.*` | `gen_ai.prompt.template.*` |

Context helpers (`setSession`, `setUser`, `setMetadata`, `setTags`, `setPromptTemplate`, `setAttributes`) take `(ctx, value)` and return a new context. Run the work inside `context.with(newCtx, fn)`.

## Caveats to check in a real trace

- **Context needs a context manager.** `register()` installs one since `@traceai/fi-core` 1.1.1, when it becomes the global provider and the app has none. In other cases set one yourself (`AsyncLocalStorageContextManager` from `@opentelemetry/context-async-hooks`).
- **Old versions lose session and user on `@traceai/openai` spans.** Below `@traceai/fi-core` 1.3.0, `startSpan` doesn't merge the context attributes, so `session.id` and `user.id` set through the helpers don't appear on them. Upgrade, and verify in Observe.
- **openai version.** `@traceai/openai` patches `openai` 4 to 7 since 0.1.15. Older versions stop at 5. Check the installed `openai` version, and tell the user if it's outside the supported range rather than downgrading it silently.
- **ESM.** Auto-patching relies on `require` hooks. In ESM apps, call the instrumentation's `manuallyInstrument(module)` with the imported client module.
- **Next.js.** Register in `instrumentation.ts` (`register()` hook), Node runtime only, and add the traceAI packages to `serverExternalPackages` if bundling breaks them. Don't change a route's runtime to make tracing work. Tell the user that edge routes need a different approach.

## Packages

All of these are on npm. Use `registerInstrumentations` with `new <Name>Instrumentation()` unless the row says otherwise.

| Code imports | Package | Export |
| --- | --- | --- |
| `openai` | `@traceai/openai` | `OpenAIInstrumentation` |
| `@anthropic-ai/sdk` | `@traceai/anthropic` | `AnthropicInstrumentation` |
| `langchain`, `@langchain/*` | `@traceai/langchain` | `LangChainInstrumentation` |
| `llamaindex` | `@traceai/llamaindex` | `LlamaIndexInstrumentation` |
| `ai` (Vercel AI SDK) | `@traceai/vercel` | `FISimpleSpanProcessor` / `FIBatchSpanProcessor` on the provider, plus `experimental_telemetry: { isEnabled: true }` on calls |
| `@mastra/core` | `@traceai/mastra` | `createFIObservability` (legacy at `@traceai/mastra/legacy`) |
| `@openai/agents` | `@traceai/openai-agents` | `OpenAIAgentsInstrumentation` / `FITracingProcessor` |
| `@google/adk` | `@traceai/fi-instrumentation-google-adk` | `GoogleADKInstrumentation` |
| Vertex AI | `@traceai/fi-instrumentation-vertexai` | `VertexAIInstrumentation` |
| LiveKit / Pipecat | `@traceai/fi-instrumentation-livekit`, `@traceai/fi-instrumentation-pipecat` | `LiveKitInstrumentation`, `PipecatInstrumentation` |
| Bedrock, Google GenAI, Mistral, Groq, Cohere, Together, Fireworks, Cerebras, DeepSeek, xAI, Ollama, vLLM, HuggingFace, Portkey, Instructor, Guardrails, MCP, BeeAI, Strands, and vector stores (Pinecone, Qdrant, Chroma, Weaviate, Milvus, LanceDB, pgvector, MongoDB, Redis) | `@traceai/<name>` (for example `@traceai/bedrock`, `@traceai/mistral`) | `<Name>Instrumentation` |

Source: https://github.com/future-agi/traceAI/tree/main/typescript/packages
