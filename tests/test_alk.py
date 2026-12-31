"""Smoke tests for claims the skills make about agent-learning-kit (fi.evals, fi.opt, fi.simulate, fi.alk).

Runs offline, without Future AGI credentials. Environment: `pip install agent-learning-kit`.
"""

import inspect
import shutil
import subprocess
import warnings

warnings.filterwarnings("ignore")

from _check import check, done, params  # noqa: E402

# --- fi.evals: evaluate() -----------------------------------------------------
from fi.evals import BatchResult, EvalResult, Turing, evaluate  # noqa: E402

r = evaluate("contains", output="The capital of France is Paris", keyword="Paris")
check("evaluate local returns EvalResult", isinstance(r, EvalResult))
check("local contains passes", r.score == 1.0 and r.passed is True and r.status == "completed", r)
batch = evaluate(["is_json", "contains"], output='{"a": 1}', keyword="a")
check("list of names returns BatchResult", isinstance(batch, BatchResult) and len(batch) == 2)
check("BatchResult.get(name)", batch.get("is_json") is not None)
check("passed defaults to score >= 0.5", EvalResult(eval_name="x", score=0.5).passed is True)
check("Turing models", {m.value for m in Turing} == {"turing_flash", "turing_small", "turing_large"})
check("evaluate signature", {"prompt", "engine", "model", "augment", "config", "feedback_store",
                             "generate_prompt", "fi_api_key", "fi_secret_key", "fi_base_url"} <= params(evaluate))

missing = evaluate("no_such_metric_xyz", output="x")
check("unknown local metric fails softly", missing.status == "failed" and missing.error)

# A missing required input is NOT a failure: status completed, score 0.0, reason "Input validation failed".
invalid = evaluate("groundedness", output="Paris is the capital of France.", context=["Its capital is Paris."])
check("missing input -> completed/0.0/'Input validation failed'",
      invalid.status == "completed" and invalid.score == 0.0 and invalid.reason.startswith("Input validation failed"),
      (invalid.status, invalid.score, invalid.reason[:60]))

# The CI-gate snippet in ci-gates.md.
schema = {"type": "object", "properties": {"answer": {"type": "string"}}, "required": ["answer"]}
good, bad = (evaluate("json_schema", output=o, schema=schema) for o in ('{"answer": "hi"}', '{"nope": 1}'))
check("json_schema gate snippet", good.passed is True and bad.passed is False, (good.reason, bad.reason))

# Without the [nli] extra, NLI metrics fall back to heuristics that miss an obvious contradiction.
# Canary: if this starts failing, the fallback improved - update the evals skill's gotchas.
try:
    import transformers  # noqa: F401
    has_nli = True
except ImportError:
    has_nli = False
if not has_nli:
    contradiction = evaluate("faithfulness", output="Paris is the capital of Germany.",
                             context="France is a country in Europe. Its capital is Paris.")
    check("faithfulness heuristic fallback misses contradiction (documented)", contradiction.score == 1.0, contradiction)
    try:
        evaluate("embedding_similarity", output="a", expected_output="b")
        check("embedding_similarity without [embeddings] raises ImportError (documented)", False)
    except ImportError:
        check("embedding_similarity without [embeddings] raises ImportError (documented)", True)

# A non-Turing model selects the LLM engine, which needs an explicit prompt= rubric (no provider call is made).
judge = evaluate("contains", output="abc", model="gemini/gemini-2.5-flash")
check("llm engine without prompt= fails", judge.status == "failed" and "prompt" in (judge.error or ""), judge.error)

# --- local metric catalog named in futureagi-evals/references/choose-an-evaluator.md
from fi.evals.local.registry import get_registry  # noqa: E402

named = """contains contains_all contains_any contains_none starts_with ends_with equals regex one_line
length_between length_less_than length_greater_than is_email contains_email contains_link contains_valid_link
is_json contains_json json_syntax json_schema json_validation schema_compliance required_fields
field_completeness field_coverage type_compliance structured_output_score quick_structured_check
hierarchy_score tree_edit_distance bleu_score rouge_score levenshtein_similarity numeric_similarity
embedding_similarity semantic_list_contains recall_score faithfulness groundedness answer_relevancy
context_precision context_recall context_entity_recall context_utilization context_relevance_to_response
noise_sensitivity rag_faithfulness rag_score precision_at_k recall_at_k mrr ndcg citation_presence
source_attribution claim_support factual_consistency contradiction_detection hallucination_score
multi_hop_reasoning function_call_accuracy function_call_exact_match function_name_match
parameter_validation tool_selection_accuracy task_completion goal_progress step_efficiency
trajectory_score reasoning_quality action_safety""".split()
available = set(get_registry().list_metrics())
check("every local metric the skill names exists", not (set(named) - available), sorted(set(named) - available))

# --- Cloud Evaluator and Protect -------------------------------------------------
from fi.evals import Evaluator, Protect  # noqa: E402

check("Protect importable", Protect is not None)
check("Protect.protect signature", {"inputs", "protect_rules", "action", "reason", "timeout", "use_flash"}
      <= params(Protect.protect))
check("Evaluator.evaluate_pipeline / get_pipeline_results",
      {"project_name", "version", "eval_data"} <= params(Evaluator.evaluate_pipeline)
      and {"project_name", "versions"} <= params(Evaluator.get_pipeline_results))
import sys  # noqa: E402

# fi.evals re-exports a `protect` function that shadows the submodule attribute, so go through sys.modules.
src = inspect.getsource(sys.modules["fi.evals.protect"])
for metric in ["toxicity", "bias_detection", "prompt_injection", "data_privacy_compliance"]:
    check(f"Protect metric '{metric}' known", f'"{metric}"' in src or f"'{metric}'" in src)

# --- fi.simulate / fi.alk.simulate ------------------------------------------------
import fi.simulate as sim  # noqa: E402

for name in ["TestRunner", "AgentInput", "AgentResponse", "AgentWrapper", "Scenario", "Persona"]:
    check(f"fi.simulate exports {name}", hasattr(sim, name))
check("fi.simulate does NOT export SimulationSpec (skill says use fi.alk.simulate)",
      not hasattr(sim, "SimulationSpec"))
check("TestRunner.run_test params", {"run_test_name", "agent_callback", "topic", "num_scenarios", "agent_definition"}
      <= params(sim.TestRunner.run_test))
for field in ["thread_id", "messages", "new_message", "persona", "situation", "expected_outcome", "tools"]:
    check(f"AgentInput.{field}", field in sim.AgentInput.model_fields)

import fi.alk.simulate as S  # noqa: E402

for name in ["SimulationSpec", "SimulationRunner", "wrap_agent", "Scenario", "Persona"]:
    check(f"fi.alk.simulate exports {name}", hasattr(S, name))

import fi.alk.redteam as redteam  # noqa: E402

check("redteam builders", hasattr(redteam, "build_redteam_manifest") and hasattr(redteam, "redteam_manifest_file"))

# --- fi.opt ------------------------------------------------------------------------
from fi.opt.base.evaluator import Evaluator as OptEvaluator  # noqa: E402
from fi.opt.datamappers import BasicDataMapper  # noqa: E402
from fi.opt.generators import LiteLLMGenerator  # noqa: E402
from fi.opt.optimizers import (  # noqa: E402
    BayesianSearchOptimizer,
    GEPAOptimizer,
    MetaPromptOptimizer,
    PromptWizardOptimizer,
    ProTeGi,
    RandomSearchOptimizer,
)
from fi.opt.utils.early_stopping import EarlyStoppingConfig  # noqa: E402,F401

check("opt Evaluator params", {"metric", "eval_template", "eval_model_name"} <= params(OptEvaluator.__init__))
check("BasicDataMapper(key_map)", "key_map" in params(BasicDataMapper.__init__))
check("LiteLLMGenerator(model, prompt_template)", {"model", "prompt_template"} <= params(LiteLLMGenerator.__init__))
check("MetaPromptOptimizer(teacher_generator)", "teacher_generator" in params(MetaPromptOptimizer.__init__))
check("MetaPrompt.optimize params", {"evaluator", "data_mapper", "dataset", "initial_prompts", "num_rounds",
                                     "eval_subset_size", "early_stopping"} <= params(MetaPromptOptimizer.optimize))
check("GEPAOptimizer(reflection_model, generator_model)",
      {"reflection_model", "generator_model"} <= params(GEPAOptimizer.__init__))
check("GEPA max_metric_calls default 150",
      inspect.signature(GEPAOptimizer.optimize).parameters["max_metric_calls"].default == 150)
check("ProTeGi(teacher_generator, beam_size)", {"teacher_generator", "beam_size"} <= params(ProTeGi.__init__))
check("RandomSearchOptimizer(generator, num_variations)",
      {"generator", "num_variations"} <= params(RandomSearchOptimizer.__init__))
check("Bayesian / PromptWizard importable", BayesianSearchOptimizer and PromptWizardOptimizer)

# --- agent-learn CLI -------------------------------------------------------------
exe = shutil.which("agent-learn")
check("agent-learn on PATH", exe is not None)
if exe:
    out = subprocess.run([exe, "--help"], capture_output=True, text=True, timeout=120).stdout
    for cmd in ["doctor", "run", "eval", "redteam", "optimize", "compare", "baseline", "report", "replay",
                "shrink", "promote-to-regression", "init", "harness"]:
        check(f"agent-learn {cmd}", cmd in out)

if exe:
    base_help = subprocess.run([exe, "baseline", "--help"], capture_output=True, text=True, timeout=120).stdout
    check("agent-learn baseline creates a baseline from one result", "baseline" in base_help.lower() and "-o" in base_help)

done()
