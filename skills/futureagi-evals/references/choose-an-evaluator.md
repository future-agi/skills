---
name: futureagi-choose-an-evaluator
description: Pick the evaluator type for a metric - local metric, Turing cloud template, LLM judge, platform custom template, or composite - with the catalog of names that exist.
---

# Choosing an evaluator

## Decision table

| The metric is... | Use | Why |
| --- | --- | --- |
| A format or exact property (JSON, schema, regex, contains, length, equality) | Local deterministic metric | Free, instant, never drifts |
| Similarity to a reference answer (BLEU, ROUGE, Levenshtein, embeddings) | Local metric | Cheap. Only valid when a reference truly exists |
| RAG grounding or retrieval quality | Local RAG metric first, Turing `groundedness`/`context_adherence` when you need a stronger judge | Local ones are fast enough to run on every row |
| Agent tool use or trajectory | Local `function_call_accuracy`, `tool_selection_accuracy`, `trajectory_score`, `step_efficiency` | Scores the structure of the agent's run, not the wording |
| Safety, tone, bias, PII, prompt injection | Turing template (`toxicity`, `pii`, `prompt_injection`, `bias_detection`, ...) | Tuned cloud judges. Protect accepts only `toxicity`, `bias_detection`, `prompt_injection` and `data_privacy_compliance`, so don't pass `pii`, `tone` or other template names to Protect |
| A product-specific rubric | Custom LLM judge (`evaluate(prompt=..., engine="llm")`), then promote it to a platform template once it's calibrated | You own the rubric; the platform version can run online and on datasets |
| Several criteria rolled into one release score | Composite eval | Weighted roll-up you can still break down |

## Local metrics (in-process, `agent-learning-kit`)

"Local" means the metric runs in your process. It doesn't always mean offline:

- `contains_valid_link` sends an HTTP HEAD request to the first URL it finds. Use `contains_link` for an offline syntax check.
- Some metrics need optional extras, and cached model or NLTK assets, to run offline.

Run `python -c "from fi.evals.local.registry import get_registry as g; print(sorted(g().list_metrics()))"` to get the live list. As of 0.3.4 there are 72, including:

- **String and format**: `contains`, `contains_all`, `contains_any`, `contains_none`, `starts_with`, `ends_with`, `equals`, `regex`, `one_line`, `length_between`, `length_less_than`, `length_greater_than`, `is_email`, `contains_email`, `contains_link`, `contains_valid_link`
- **JSON and structure**: `is_json`, `contains_json`, `json_syntax`, `json_schema`, `json_validation`, `schema_compliance`, `required_fields`, `field_completeness`, `field_coverage`, `type_compliance`, `structured_output_score`, `quick_structured_check`, `hierarchy_score`, `tree_edit_distance`
- **Reference similarity**: `bleu_score`, `rouge_score`, `levenshtein_similarity`, `numeric_similarity`, `embedding_similarity`, `semantic_list_contains`, `recall_score`
- **RAG and retrieval**: `faithfulness`, `groundedness`, `answer_relevancy`, `context_precision`, `context_recall`, `context_entity_recall`, `context_utilization`, `context_relevance_to_response`, `noise_sensitivity`, `rag_faithfulness`, `rag_score`, `precision_at_k`, `recall_at_k`, `mrr`, `ndcg`, `citation_presence`, `source_attribution`, `claim_support`
- **Factuality**: `factual_consistency`, `contradiction_detection`, `hallucination_score`, `multi_hop_reasoning`
- **Agents and tools**: `function_call_accuracy`, `function_call_exact_match`, `function_name_match`, `parameter_validation`, `tool_selection_accuracy`, `task_completion`, `goal_progress`, `step_efficiency`, `trajectory_score`, `reasoning_quality`, `action_safety`

**Extras matter.**

- The NLI-based metrics (`faithfulness`, `hallucination_score`, `factual_consistency`, `contradiction_detection`, `claim_support`) use a transformer NLI model only when `agent-learning-kit[nli]` is installed (it pulls in torch). Without it they silently fall back to lexical heuristics that miss contradictions.
- `embedding_similarity` and the other semantic metrics need `[embeddings]`; without it, `embedding_similarity` raises `ImportError`.
- Some metrics need structured inputs: the RAG metrics take `input` plus `context`, and the agent metrics take a `trajectory`.
- Whatever you pick, run it on a known-good **and** a known-bad example before relying on it.

`augment=True, model=...` runs the local heuristic first and then has an LLM refine it. It's supported for `faithfulness`, `hallucination_score`, `task_completion`, `action_safety`, `reasoning_quality`, `claim_support` and `factual_consistency`.

## Turing cloud templates

Built-in templates run on Future AGI's judge models (`turing_flash` is fastest, `turing_large` is most capable). Don't hard-code the list, because it's served live:

- MCP: `list_eval_templates` (filter with `owner_filter: "system"`), then `get_eval_template` for the required inputs.
- Docs: https://docs.futureagi.com/docs/evaluation/builtin has one page per template.
- SDK: the names ship as classes in `fi.evals.templates`.

Common ones include `groundedness`, `context_adherence`, `context_relevance`, `chunk_attribution`, `chunk_utilization`, `completeness`, `factual_accuracy`, `detect_hallucination`, `task_completion`, `evaluate_function_calling`, `prompt_adherence`, `toxicity`, `pii`, `prompt_injection`, `content_moderation`, `bias_detection`, `tone`, `is_helpful`, `is_concise`, `conversation_coherence` and `conversation_resolution`. There's also a `customer_agent_*` family for support agents, plus audio and image templates (`audio_quality`, `ASR/STT_accuracy`, `TTS_accuracy`, `caption_hallucination`, `ocr_evaluation`).

## Custom LLM judge: writing the rubric

- Give it one criterion and a binary or 3-point scale, and anchor each level with a concrete example taken from real traces.
- Say what to do with refusals, empty output and off-topic replies, because judges silently guess on these.
- Ask for the reason before the score.
- Pin the judge model and keep it out of the family being judged when you can.
- Start in code with `evaluate(prompt=..., engine="llm", model=...)`. `generate_prompt=True` expands a one-line description into a rubric, but review what it produces.

## Platform custom templates

Promote a calibrated judge into a template so it can run on datasets, on traces (online), and in the UI.

- MCP `create_eval_template` takes `eval_type` `llm` | `code` | `agent`, `output_type` `pass_fail` | `percentage` | `deterministic`, `instructions` with `{{variable}}` placeholders (`template_format` `mustache` or `jinja`), `model`, and an optional `pass_threshold`. Examples for the judge go into `instructions`; `few_shot_examples` exists only on older servers.
- Always try it on a handful of known-good and known-bad inputs before attaching the template anywhere; each call is billed. Before you save it: `test_evaluation` with the whole definition (`criteria`, `output_type`, `required_keys`, and the inputs in `config.mapping`). After you save it: `run_evaluation` with `template_id` and `mapping`. A server without `run_evaluation` runs a saved one with `test_evaluation` (`template_id`, `name`, `output_type` and the texts in `config.mapping`).
- `code` templates suit deterministic checks that need platform data. `agent` templates can call tools or knowledge bases.
- Docs: https://docs.futureagi.com/docs/evaluation/guides/custom-evals

## Advanced options

- **Composite evals** roll several templates into one weighted score: https://docs.futureagi.com/docs/evaluation/concepts/composite-evals
- **Ground truth** grades against an uploaded reference set: https://docs.futureagi.com/docs/evaluation/concepts/ground-truth
- **Error localization** points at the part of the output that failed. Turn it on in the app while you're debugging an evaluator; only older MCP servers have an input for it (`error_localizer`): https://docs.futureagi.com/docs/evaluation/concepts/error-localization
- **Bring your own judge model**: https://docs.futureagi.com/docs/evaluation/guides/custom-models
