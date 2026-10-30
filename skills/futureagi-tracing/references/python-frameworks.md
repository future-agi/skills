---
name: futureagi-tracing-python-frameworks
description: Every Python traceAI instrumentor - framework signal, PyPI package, import, and instrument call, with publish status as of October 2026.
---

# Python instrumentors

Unless a row says otherwise, the call is `from <module> import <Class>; <Class>().instrument(tracer_provider=trace_provider)`. Match the import at the AI call site. If the installed package's README disagrees with this table, the README wins.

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
| `fireworks` | `traceAI-fireworks` | `traceai_fireworks` | `FireworksInstrumentor` |
| `cerebras` | `traceAI-cerebras` | `traceai_cerebras` | `CerebrasInstrumentor` |
| DeepSeek client | `traceAI-deepseek` | `traceai_deepseek` | `DeepSeekInstrumentor` |
| xAI client | `traceAI-xai` | `traceai_xai` | `XAIInstrumentor` |
| `ollama` | `traceAI-ollama` | `traceai_ollama` | `OllamaInstrumentor` |
| `vllm` | `traceAI-vllm` | `traceai_vllm` | `VLLMInstrumentor` |
| `huggingface_hub` | `traceAI-huggingface` | `traceai_huggingface` | `HuggingFaceInstrumentor` |
| `litellm` | `traceAI-litellm` | `traceai_litellm` | `LiteLLMInstrumentor` (instrument before importing `completion`) |
| `portkey_ai` | `traceAI-portkey` | `traceai_portkey` | `PortkeyInstrumentor` |

## Agent and orchestration frameworks

| Code imports | Install | Module | Instrument with |
| --- | --- | --- | --- |
| `langchain`, `langchain_core`, `langgraph` | `traceAI-langchain` | `traceai_langchain` | `LangChainInstrumentor` (also `LangGraphInstrumentor`) |
| `llama_index` | `traceAI-llamaindex` | `traceai_llamaindex` | `LlamaIndexInstrumentor` |
| `agents` (OpenAI Agents SDK) | `traceAI-openai-agents` | `traceai_openai_agents` | `OpenAIAgentsInstrumentor` |
| `claude_agent_sdk` | `traceai-claude-agent-sdk` | `traceai_claude_agent_sdk` | `ClaudeAgentInstrumentor` |
| `google.adk` | `traceAI-google-adk` | `traceai_google_adk` | `GoogleADKInstrumentor` |
| `crewai` | `traceAI-crewai` | `traceai_crewai` | `CrewAIInstrumentor` |
| `autogen` / `autogen_agentchat` | `traceAI-autogen` | `traceai_autogen` | `AutogenInstrumentor` |
| `smolagents` | `traceAI-smolagents` | `traceai_smolagents` | `SmolagentsInstrumentor` |
| `pydantic_ai` | `traceai-pydantic-ai` | `traceai_pydantic_ai` | `PydanticAIInstrumentor`, or `instrument_pydantic_ai(tp)` |
| `dspy` | `traceAI-DSPy` | `traceai_dspy` | `DSPyInstrumentor` |
| `haystack` | `traceAI-haystack` | `traceai_haystack` | `HaystackInstrumentor` |
| `instructor` | `traceAI-instructor` | `traceai_instructor` | `InstructorInstrumentor` |
| `guardrails` | `traceAI-guardrails` | `traceai_guardrails` | `GuardrailsInstrumentor` |
| `mcp` (client or server) | `traceAI-mcp` | `traceai_mcp` | `MCPInstrumentor` |
| `agno` | `traceai-agno` | `traceai_agno` | `configure_agno_tracing(tracer_provider=tp)`, called before importing agno |
| `beeai_framework` | `traceai-beeai` | `traceai_beeai` | `configure_beeai_tracing(tracer_provider=tp)` |
| `strands` | `traceai-strands` | `traceai_strands` | `configure_strands_tracing(tracer_provider=tp)` |

## Voice

| Code imports | Install | Module | Instrument with |
| --- | --- | --- | --- |
| `livekit.agents` | `traceAI-livekit` | `traceai_livekit` | `register(..., set_global_tracer_provider=True)`, then `enable_fi_attribute_mapping()` |
| `pipecat` | `traceAI-pipecat` | `traceai_pipecat` | `register(..., set_global_tracer_provider=True)`, then `enable_fi_attribute_mapping()` |

## Vector stores (retriever spans)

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

## Not published yet

`traceAI-a2a` and `traceAI-minimax` exist in source but aren't on PyPI. The `traceai` one-line installer isn't published, and the PyPI name `traceai` belongs to an unrelated project. Use manual FITracer spans, or install from the traceAI repo only if the user accepts that.

## Combining instrumentors

Instrument the highest-level framework the app uses (for example LangChain), and add provider instrumentors only for calls made outside that framework. Instrument vector stores when retrieval quality matters, because retriever spans are what RAG evals map to.

Source: https://github.com/future-agi/traceAI/tree/main/python/frameworks
Docs: https://docs.futureagi.com/docs/sdk/tracing/instrumentors (some class names there are wrong; this table matches the code)
