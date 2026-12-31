---
name: futureagi-ci-gates
description: Fail a pull request or release on eval results - local pytest gates with evaluate(), platform-tracked pipeline runs, and agent-learn release gates.
---

# CI gates

Future AGI never triggers your pipeline. Your CI calls the SDK. Put evals in their **own environment** with `pip install agent-learning-kit`, and store `FI_API_KEY` and `FI_SECRET_KEY` as CI secrets. Docs: https://docs.futureagi.com/docs/evaluation/guides/cicd (ignore its `ai-evaluation` install line).

## Choose the gate

| Need | Use |
| --- | --- |
| Fast, deterministic, free checks on every PR | Local metrics through `evaluate()` in pytest |
| Model-graded checks with history across versions in the platform | `Evaluator.evaluate_pipeline` and `get_pipeline_results` |
| Agent behavior (multi-turn, tools) as a release check | `agent-learn` suites and manifests with JUnit or SARIF output |

## 1. pytest with `evaluate()`

The pattern: load a frozen dataset file, run the app (or recorded outputs) per row, score each row, and assert on the aggregate with an explicit threshold. Fail on errored rows too.

```python
from fi.evals import evaluate

def test_replies_match_schema(rows, reply_schema):   # rows: fixture loading a frozen JSONL
    results = [evaluate("json_schema", output=r["output"], schema=reply_schema) for r in rows]
    broken = [r for r in results if r.status != "completed" or r.reason.startswith("Input validation failed")]
    assert not broken, f"{len(broken)} rows not evaluated, first: {broken[0].error or broken[0].reason}"
    rate = sum(r.passed for r in results) / len(results)
    assert rate >= 0.98, f"schema pass rate {rate:.0%} < 98%"
```

Check the metric's input names with `get_registry().create(name, {}).input_model.model_fields` before you write the gate. A misnamed input raises no error: from 0.3.9 its result has `status="failed"` and no score, and up to 0.3.8 it scores 0.0 with "Input validation failed" as the reason. The `broken` line above catches both.

- Use thresholds taken from the current baseline (for example, baseline minus an agreed tolerance), not aspirational ones.
- Print the failing rows' reasons in the assertion message so the PR author can act without rerunning.
- Keep Turing and LLM-judge checks in a separate, clearly named job, because they cost money and are slower.
- For local NLI metrics (`faithfulness` and similar), install `agent-learning-kit[nli]` in the CI image. Without it they silently fall back to weak heuristics. Pin a row that should fail, so you can see the gate catch it.

## 2. Platform-tracked pipeline runs

`Evaluator().evaluate_pipeline(project_name=..., version=..., eval_data=[{"eval_template": "tone", "model_name": "turing_flash", "inputs": {"output": [reply]}}])` submits a versioned run, and `get_pipeline_results(project_name=..., versions=[...])` reads it back for comparison. Poll until it's complete, then gate on the comparison and post the table as a PR comment. The docs page above has a full GitHub Actions example. Swap in `agent-learning-kit` where it says `ai-evaluation`.

## 3. `agent-learn` release gates

ALK runs suites and simulations locally, and emits `--junit`, `--sarif` or `--markdown` for CI annotations:

- `agent-learn init --preset ci` scaffolds a CI preset.
- `agent-learn eval <suite.json>` runs an eval suite.
- `agent-learn run <manifest.json>` runs a simulation manifest (`--no-eval` to skip scoring).
- Don't gate on `agent-learn redteam` (0.3.9): it doesn't test your agent. Use the `futureagi-red-team` skill.
- `agent-learn baseline <result.json> -o <baseline.json>` creates a baseline from one run's results. `agent-learn compare <baseline.json> <current.json>` runs the regression comparison.
- `agent-learn doctor` checks the local setup (it runs offline).

Run `agent-learn <command> --help` for flags. Manifests list `required_env`; in CI, set real provider keys only for the agents that need them.

## Gate design

- **Gate on regressions, not absolutes.** "No metric drops more than X from main" survives model drift better than "score ≥ 0.9".
- **Block on guardrail metrics** (safety, PII, format), and **warn** on quality metrics whose judges aren't calibrated yet.
- **Make flaky gates visible.** If a judge-based gate flips on reruns, measure its variance and widen the tolerance, or move it to a nightly job. Don't let people learn to ignore it.
