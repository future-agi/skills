---
name: futureagi-evals
description: Set up and run evals on Future AGI - metrics, LLM judges, datasets, experiments, scoring of live traffic, CI gates. Use to score, benchmark, compare variants or regression-test any LLM app, also a RAG bot, or for fi.evals, evaluate() and eval templates.
---

# Future AGI evaluations

Your job is to produce evidence someone can make a decision with: a metric set that matches the decision, evaluators you've checked against real examples, results that hold up when someone looks closely, and a way to keep measuring.

**Another job?** Load that skill instead, if it is installed - a judge checked against people's labels: `futureagi-human-review`; alerts and dashboards: `futureagi-monitoring`.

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

- choosing the evaluator for a metric (local metric, Turing template, LLM judge, custom template, composite) and the metric catalog: [references/choose-an-evaluator.md](references/choose-an-evaluator.md)
- scoring a dataset or comparing prompt/model variants as experiments: [references/datasets-and-experiments.md](references/datasets-and-experiments.md)
- scoring production traces continuously or backfilling with eval tasks: [references/online-evals.md](references/online-evals.md)
- checking an LLM judge against human labels, and feeding corrections back: [references/judge-calibration.md](references/judge-calibration.md)
- failing a pull request or release on eval results: [references/ci-gates.md](references/ci-gates.md)
- credentials, MCP/SDK/REST access, packages, docs access: [references/platform.md](references/platform.md)

## Workflow

### 1. Name the decision before the metric

Ask what the user will do with the number, unless the request already says: ship or hold a change, pick between variants, catch regressions in CI, or watch production. The decision sets everything else. Offline evals (datasets, experiments, CI) answer "is this change better?" Online evals (eval tasks on traces) answer "is production still OK?" If the user needs both, settle which comes first.

Inspect before asking. Read the app's prompts, tool schemas, existing traces (`search_traces`), datasets (`list_datasets`) and any eval code in the repo. Most questions answer themselves.

### 2. Agree on the metric set

Present one table, revise it with the user, and don't build anything until they confirm it:

| Priority | Metric | Status (existing/new) | What failure it catches | Evidence it needs | Evaluator (step 3) |
| --- | --- | --- | --- | --- | --- |

A good metric names one observable behavior, can actually be measured with the data that exists, and would change the decision. Challenge vague metrics like "quality" or "accuracy" and propose sharper ones, such as "cites a retrieved chunk for every factual claim" or "calls `refund_order` only after `lookup_order`". Keep guardrail metrics (safety, PII, latency, cost) separate from improvement targets, so a gain on one isn't paid for by a silent loss on another.

If the user can't say what good looks like yet, don't invent metrics. Run failure discovery on real traces first (the `futureagi-investigate` skill, or error clusters via `list_error_clusters`) and turn the recurring failure modes into metrics.

### 3. Pick the cheapest evaluator that's valid

Go in this order and stop at the first one that measures the behavior:

1. A deterministic local metric (`contains`, `is_json`, `json_schema`, `regex`, `equals`).
2. A local NLI or embedding metric (`faithfulness`, `hallucination_score`, `embedding_similarity`). These need the `agent-learning-kit[nli]` or `[embeddings]` extra; see the gotchas.
3. A Turing cloud template (`turing_flash`, `turing_small`, `turing_large`).
4. A custom LLM judge.
5. A platform custom template.

Don't default to an LLM judge. When two options trade off cost against fidelity, show both and let the user choose. See [references/choose-an-evaluator.md](references/choose-an-evaluator.md).

### 4. Check every judge before trusting it

Any model-graded evaluator, Turing or custom, has to agree with human labels on real examples before its scores can gate anything. A judge that's never been checked is a hypothesis. Use [references/judge-calibration.md](references/judge-calibration.md); the `futureagi-human-review` skill runs the labeling itself. Name each score after what it measures (`refund_policy_adherence`), not after how it's computed (`gpt_judge_2`). Keep one criterion per evaluator and keep names stable, because experiments are compared by name.

### 5. Run small, then run for real

Smoke-test on 3 to 5 rows and read every output and reason. Then run the full set (after approval, if it costs credits). Read results in this order:

1. **Integrity**: completed rows against errored rows (`status`, `error`). An average over the rows that survived hides the ones that failed.
2. **Failures**: read the lowest-scoring examples and their `reason`, not just the mean.
3. **Comparison**: compare variants on the same dataset version, row by row. With fewer than about 100 rows, call small differences noise unless they repeat across runs.
4. **Slices**: compare by scenario, intent or user segment when the metadata carries them. A slice that isn't in the metadata can't be reported.

### 6. Make it continuous

Close the loop the decision needs: a CI gate ([references/ci-gates.md](references/ci-gates.md)), an online eval task ([references/online-evals.md](references/online-evals.md)) with an alert (the `futureagi-monitoring` skill), or failing traces routed back into the dataset (the `futureagi-agent-improvement` skill). Report what you built, with links, and which decision it now supports.

## `evaluate()` essentials

`pip install agent-learning-kit`, then `from fi.evals import evaluate`. The engine depends on what you pass:

| You pass | Engine | Needs |
| --- | --- | --- |
| a registered metric name, no `model` | `local` (in-process) | no credentials; some metrics need extras or assets, and `contains_valid_link` uses the network |
| `model="turing_flash" \| "turing_small" \| "turing_large"` | `turing` (Future AGI cloud) | `FI_API_KEY`, `FI_SECRET_KEY` |
| any other `model` (a LiteLLM string such as `gemini/gemini-2.5-flash`) | `llm` (judge) | an explicit `prompt=` rubric (a model with only a metric name fails) plus that provider's key, e.g. `GEMINI_API_KEY`. To have an LLM refine a supported local metric, use `augment=True` |
| `prompt="...criteria..."` with `engine="llm"` | custom LLM judge | a provider key |

```python
from fi.evals import evaluate

evaluate("contains", output="Paris is the capital", keyword="Paris")             # local
evaluate("toxicity", output=reply, model="turing_flash")                         # cloud template
evaluate(prompt="Score 0-1: does the reply resolve the user's question?",
         output=reply, input=question, engine="llm", model="gemini/gemini-2.5-flash")
```

- It returns `EvalResult(eval_name, score, passed, reason, latency_ms, status, error, metadata)`. A list of names returns a `BatchResult`, which you can iterate or call `.get(name)` on.
- `passed` defaults to `score >= 0.5`. Set your own threshold for gating and say what it is.
- Input names are mapped for you (`output` to response, `context` to contexts, `input` or `query` to query, `expected_output` to reference), but each metric needs particular inputs. For example, `groundedness` needs `input` as well as `context`, and the agent metrics (`task_completion`, `trajectory_score`, ...) need a `trajectory`.
- **A missing input depends on the version.** From `agent-learning-kit` 0.3.9 it gives `status="failed"`, `score=None` and an `error` that starts with `Input validation failed`. Up to 0.3.8 it returned `status="completed"`, `score=0.0` and only the `reason` started with `Input validation failed`: on those versions check the `reason` before you trust any zero.
- A batch shares one engine and model; names aren't routed individually. With a Turing model, every name goes to the cloud: local-only names fail, while names that also exist as cloud templates (such as `is_json`) succeed. Split the calls when some metrics should run locally and others in Turing.
- To verify code without credentials, run a local metric first, then switch the engine. Always include one known-bad example, so you can see the metric actually fail.

## Gotchas

| Mistake | Fix |
| --- | --- |
| `pip install ai-evaluation` (from older docs) | `pip install agent-learning-kit`, same `fi.evals` imports |
| Installing `futureagi` into the eval environment | Keep evals in their own environment, or use MCP for prompts and datasets |
| Treating `sampling_rate` as a fraction | `create_eval_task` takes a percentage from 1 to 100 |
| `run_dataset_evals` with template IDs | It takes the **attached** eval IDs from `list_dataset_evaluations(eval_type="user")` |
| Local-only metric names failing in a batch with `model="turing_*"` | A batch uses one engine, so split local and cloud metrics into separate calls |
| Local `faithfulness`, `hallucination_score`, `factual_consistency`, `contradiction_detection` or `claim_support` without the `[nli]` extra | They silently fall back to lexical heuristics, which passed "Paris is the capital of Germany" against a context saying Paris is France's capital. Install `agent-learning-kit[nli]`, or use a Turing template |
| `embedding_similarity` raising `ImportError` | It needs `agent-learning-kit[embeddings]` (sentence-transformers) |
| Trusting `score=0.0` | On 0.3.8 or older, check `reason` for `Input validation failed` (a missing required input) |
| Trusting an aggregate over errored rows | Check completed and errored counts first |
| Renaming an evaluator between runs | Stable names are join keys; create a new name only for a new criterion |
