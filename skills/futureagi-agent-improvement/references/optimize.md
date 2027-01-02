---
name: futureagi-prompt-optimization
description: Run prompt optimization on the Future AGI platform or locally with fi.opt (agent-learning-kit) - choosing an optimizer, wiring dataset, evaluator and data mapper, controlling cost, and reviewing the result.
---

# Prompt optimization

An optimizer searches for prompt variants that score higher on your evaluator over your dataset. It's only as good as those two inputs. A weak evaluator gets gamed and a narrow dataset gets overfit, so finish the loop's steps 2 to 5 first.

## Choose an optimizer

The same six exist on the platform and in `fi.opt`. Docs: https://docs.futureagi.com/docs/optimization/concepts/choosing-an-optimizer

| Optimizer | Platform `optimizer_algorithm` | `fi.opt.optimizers` class | Use when |
| --- | --- | --- | --- |
| Random search | `random_search` | `RandomSearchOptimizer` | A cheap baseline: is there easy headroom? |
| Bayesian search | `bayesian` | `BayesianSearchOptimizer` | Choosing few-shot examples and instructions with a fixed budget |
| Meta-prompt | `metaprompt` | `MetaPromptOptimizer` | A teacher model rewrites the prompt from failure feedback. A good default |
| ProTeGi | `protegi` | `ProTeGi` (no `Optimizer` suffix) | Textual "gradients": targeted edits for specific error patterns |
| PromptWizard | `promptwizard` | `PromptWizardOptimizer` | Joint refinement of instructions and examples |
| GEPA | `gepa` | `GEPAOptimizer` | The widest search, with reflection on failures. The most expensive |

Start with meta-prompt or ProTeGi. Use GEPA when the budget allows and the cheaper ones plateau.

## On the platform (MCP)

1. The dataset needs a prompt output column created by **Run Prompt** (`add_dataset_prompt`). Optimization targets that column.
2. Attach at least one evaluation to the dataset. A run needs one, also where an older server's schema doesn't ask for it.
3. Call `create_optimization_run` with `name`, `column_id`, `optimizer_algorithm`, `optimizer_model_id` (a model name; it writes the prompts and runs them), `user_eval_template_ids` (ids from `list_dataset_evaluations` with `eval_type: "user"`, not from `list_eval_templates`) and `optimizer_config`. Omit `optimizer_config` for the defaults, or send exactly the keys of the algorithm:

   | Algorithm | Keys of `optimizer_config` |
   | --- | --- |
   | `random_search` | `num_variations` |
   | `bayesian` | `min_examples`, `max_examples`, `n_trials` |
   | `metaprompt` | `task_description`, `num_rounds` |
   | `protegi` | `beam_size`, `num_gradients`, `errors_per_gradient`, `prompts_per_gradient`, `num_rounds` |
   | `promptwizard` | `mutate_rounds`, `refine_iterations`, `beam_size` |
   | `gepa` | `max_metric_calls` |

   A missing or unknown key is refused, and the error names it (there is no `num_trials`). The run starts at once and costs credits, so state the expected size and get approval first.
4. Poll `get_optimization_run`. The statuses are `not_started`, `pending` (a new run), `running`, `completed`, `failed` and `cancelled`. Stop at a terminal state; the UI calls `pending` "Queue". Re-running a cancelled run starts over.
5. A run samples at most 50 rows, and the UI's default Max Metric Calls is 40.

Docs: https://docs.futureagi.com/docs/optimization/guides/run-an-optimization and https://docs.futureagi.com/docs/optimization/guides/read-optimization-results

## Locally with `fi.opt`

`pip install agent-learning-kit`. The generator and teacher models go through LiteLLM, so their provider keys (for example `OPENAI_API_KEY`) must be set. A missing generator key quietly produces empty outputs, so smoke-test one row first.

```python
from fi.opt.base.evaluator import Evaluator
from fi.opt.datamappers import BasicDataMapper
from fi.opt.generators import LiteLLMGenerator
from fi.opt.optimizers import MetaPromptOptimizer

evaluator = Evaluator(eval_template="task_completion", eval_model_name="turing_flash")   # or metric=<local metric>
mapper = BasicDataMapper(key_map={"input": "question", "output": "generated_output"})  # eval input -> row key
teacher = LiteLLMGenerator(model="gpt-4o", prompt_template="{prompt}")   # teacher must use the "{prompt}" passthrough
optimizer = MetaPromptOptimizer(teacher_generator=teacher)
result = optimizer.optimize(evaluator=evaluator, data_mapper=mapper, dataset=rows,
                            initial_prompts=[current_prompt], num_rounds=3, eval_subset_size=40)
print(result.final_score, result.best_generator.get_prompt_template())
```

- `dataset` is a list of dicts. Prompts reference row keys as `{key}`. `generated_output` is the model's output for the row.
- The result has `best_generator`, `final_score`, `history` (per-round scores), `early_stopped`, `stop_reason`, `total_iterations` and `total_evaluations`.
- Other constructors:
  - `GEPAOptimizer(reflection_model=..., generator_model="gpt-4o-mini")`, with `optimize(..., max_metric_calls=150)`. That's the SDK default; start lower.
  - `ProTeGi(teacher_generator=..., beam_size=4)`.
  - `RandomSearchOptimizer(generator=..., num_variations=5)`, which takes no `initial_prompts`.
- Early stopping: pass `early_stopping=EarlyStoppingConfig(...)` from `fi.opt.utils.early_stopping`.
- Docs: https://docs.futureagi.com/docs/optimization/guides/optimize-from-the-sdk (swap its `pip install agent-opt` for `agent-learning-kit`)

Agent-level optimization (tools, workflows, multi-agent) is a separate ALK system: `agent-learn optimize <manifest>`, with the backends `gepa`, `tpe`, `evolution_elo`, `bandit`, `society` and `regression_replay`. Its names don't match the platform's.

## Cost control

Optimization cost is roughly the number of metric calls × (one generation + one evaluation). Estimate it before you start: rows × rounds × candidates. Use a cheap judge (`turing_flash` or a local metric) during the search, and re-score only the finalists with the strong evaluator.

## Review the winning prompt like a code change

- **Diff it** against the original. Look for dropped constraints (safety rules, output format, refusal policy) and for content stuffed in from dataset examples.
- **Re-score it on the held-out rows** that the optimizer never saw. A large gap between search and holdout scores means overfitting.
- **Check the guardrail metrics**: did the gain cost latency, length or safety?
- **Ship it as a new prompt version** (the `futureagi-prompts` skill) and run it through the experiment and gate in steps 7 and 8. Never paste it straight into production.
