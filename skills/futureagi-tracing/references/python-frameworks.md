---
name: futureagi-tracing-python-frameworks
description: The common Python traceAI instrumentors - framework signal, PyPI package, import and instrument call, as of January 2027 - and where to find the others.
---

# Python instrumentors

These are the common packages, not all of them. For a library without a row, see [below](#a-library-without-a-row). Unless a row says otherwise, the call is `from <module> import <Class>; <Class>().instrument(tracer_provider=trace_provider)`. Match the import at the AI call site. If the installed package's README disagrees with this table, the README wins.

## Model providers

| Code imports | Install | Module | Instrumentor |
| --- | --- | --- | --- |
| `openai` (including `AzureOpenAI`) | `traceAI-openai` | `traceai_openai` | `OpenAIInstrumentor` |
| `anthropic` | `traceAI-anthropic` | `traceai_anthropic` | `AnthropicInstrumentor` |
| `google.genai` | `traceAI-google-genai` | `traceai_google_genai` | `GoogleGenAIInstrumentor` |
| `vertexai` | `traceAI-vertexai` | `traceai_vertexai` | `VertexAIInstrumentor` |
| `boto3` bedrock-runtime | `traceAI-bedrock` | `traceai_bedrock` | `BedrockInstrumentor` |
| `mistralai` | `traceAI-mistralai` | `traceai_mistralai` | `MistralAIInstrumentor` |
| `groq` | `traceAI-groq` | `traceai_groq` | `GroqInstrumentor` |
| `cohere` | `traceAI-cohere` | `traceai_cohere` | `CohereInstrumentor` |
| `together` | `traceAI-together` | `traceai_together` | `TogetherInstrumentor` |
| `openai` client with a Fireworks `base_url` (not the native `fireworks` SDK) | `traceAI-fireworks` | `traceai_fireworks` | `FireworksInstrumentor` |
| `cerebras` | `traceAI-cerebras` | `traceai_cerebras` | `CerebrasInstrumentor` |
| DeepSeek client | `traceAI-deepseek` | `traceai_deepseek` | `DeepSeekInstrumentor` |
| xAI client | `traceAI-xai` | `traceai_xai` | `XAIInstrumentor` |
| `ollama` | `traceAI-ollama` | `traceai_ollama` | `OllamaInstrumentor` |
| `openai` client calling a vLLM server (not native `vllm.LLM`) | `traceAI-vllm` | `traceai_vllm` | `VLLMInstrumentor(vllm_base_urls=["host:port"])`. The default matches only `localhost:8000` |
| `huggingface_hub` | `traceAI-huggingface` | `traceai_huggingface` | `HuggingFaceInstrumentor` |
| `litellm` | `traceAI-litellm` | `traceai_litellm` | `LiteLLMInstrumentor` (instrument before importing `completion`) |
| `portkey_ai` | `traceAI-portkey` | `traceai_portkey` | `PortkeyInstrumentor` |
| `openai` client with MiniMax's `base_url` | `traceAI-minimax` | `traceai_minimax` | `MiniMaxInstrumentor` |

## Agent and orchestration frameworks

| Code imports | Install | Module | Instrument with |
| --- | --- | --- | --- |
| `langchain`, `langchain_core`, `langgraph` | `traceAI-langchain` | `traceai_langchain` | `LangChainInstrumentor` covers both LangChain and LangGraph. `LangGraphInstrumentor` is a deprecated no-op, so don't use it |
| `llama_index` | `traceAI-llamaindex` | `traceai_llamaindex` | `LlamaIndexInstrumentor` |
| `agents` (OpenAI Agents SDK) | `traceAI-openai-agents` | `traceai_openai_agents` | `OpenAIAgentsInstrumentor` |
| `claude_agent_sdk` | `traceai-claude-agent-sdk` | `traceai_claude_agent_sdk` | `ClaudeAgentInstrumentor` |
| `google.adk` | `traceAI-google-adk` | `traceai_google_adk` | `GoogleADKInstrumentor` |
| `crewai` | `traceAI-crewai` | `traceai_crewai` | `CrewAIInstrumentor` |
| `autogen_agentchat` (AgentChat ≥ 0.4; legacy `autogen` isn't covered) | `traceAI-autogen` | `traceai_autogen` | `AutogenInstrumentor` |
| `smolagents` | `traceAI-smolagents` | `traceai_smolagents` | `SmolagentsInstrumentor` |
| `pydantic_ai` | `traceai-pydantic-ai` | `traceai_pydantic_ai` | `PydanticAIInstrumentor`, or `instrument_pydantic_ai(tp)` |
| `dspy` | `traceAI-DSPy` | `traceai_dspy` | `DSPyInstrumentor` |
| `haystack` | `traceAI-haystack` | `traceai_haystack` | `HaystackInstrumentor` |
| `instructor` | `traceAI-instructor` | `traceai_instructor` | `InstructorInstrumentor` |
| `guardrails` | `traceAI-guardrails` | `traceai_guardrails` | `GuardrailsInstrumentor` |
| `mcp` (client or server) | `traceAI-mcp` | `traceai_mcp` | `MCPInstrumentor` |
| `a2a` (`a2a-sdk` below 2) | `traceAI-a2a` | `traceai_a2a` | `A2AInstrumentor` |
| `agno` | `traceai-agno[agno]` | `traceai_agno` | `configure_agno_tracing(tracer_provider=tp)`, called before importing agno |
| `beeai_framework` | `traceai-beeai[beeai]` | `traceai_beeai` | `configure_beeai_tracing(tracer_provider=tp)` |
| `strands` | `traceai-strands` | `traceai_strands` | `configure_strands_tracing(tracer_provider=tp)` |

## Voice

| Code imports | Install | Module | Instrument with |
| --- | --- | --- | --- |
| `livekit.agents` | `traceAI-livekit` | `traceai_livekit` | `register(..., set_global_tracer_provider=True)`, then `enable_fi_attribute_mapping()` |
| `pipecat` | `traceAI-pipecat` plus `pipecat-ai[tracing]` | `traceai_pipecat` | `register(..., set_global_tracer_provider=True)`, then `enable_fi_attribute_mapping()`, **and** `PipelineTask(..., enable_tracing=True)` |

## Vector stores (database spans)

These emit database-operation spans (`db.*` attributes, result counts and IDs). They aren't retriever spans and don't carry the retrieved text, so RAG evals can't map to them.

| Code imports | Install | Module | Instrumentor |
| --- | --- | --- | --- |
| `pinecone` | `traceAI-pinecone` | `traceai_pinecone` | `PineconeInstrumentor` |
| `qdrant_client` | `traceAI-qdrant` | `traceai_qdrant` | `QdrantInstrumentor` |
| `chromadb` | `traceAI-chromadb` | `traceai_chromadb` | `ChromaDBInstrumentor` |
| `weaviate` | `traceAI-weaviate` | `traceai_weaviate` | `WeaviateInstrumentor` |
| `pymilvus` | `traceAI-milvus` | `traceai_milvus` | `MilvusInstrumentor` |
| `lancedb` | `traceAI-lancedb` | `traceai_lancedb` | `LanceDBInstrumentor` |
| `pgvector` | `traceAI-pgvector` | `traceai_pgvector` | `PgVectorInstrumentor` |
| `pymongo` (vector search) | `traceAI-mongodb` | `traceai_mongodb` | `MongoDBInstrumentor` |
| `redis` (vector search) | `traceAI-redis` | `traceai_redis` | `RedisInstrumentor` |

## Not a traceAI package

The PyPI name `traceai` belongs to an unrelated project. Never install it.

## A library without a row

Look for its package before you write manual spans: there are many more in [python/frameworks](https://github.com/future-agi/traceAI/tree/main/python/frameworks). The README in the library's folder has the install line and the call. Most names are `traceAI-<library>`; check that the package is on PyPI. Only when there is none, use manual FITracer spans.

## Combining instrumentors

Instrument the highest-level framework the app uses (for example LangChain), and add provider instrumentors only for calls made outside that framework. For RAG evaluation, you need a **retriever** span that carries the retrieved documents. Framework instrumentors (LangChain, LlamaIndex) produce one, or you can add a manual FITracer span with `fi_span_kind=FiSpanKindValues.RETRIEVER`. Vector-store instrumentors add database latency and volume on top of that.

Docs: https://docs.futureagi.com/docs/sdk/tracing/instrumentors (some class names there are wrong; this table matches the code)
