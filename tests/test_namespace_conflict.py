"""Canary for the `fi` namespace conflict the ground rules describe.

Environment: `futureagi` and `agent-learning-kit` installed into ONE environment (any order).
The skills tell agents to keep them apart because one side breaks. This test passes while
that's still true and FAILS once the packages coexist, which is the signal to update
shared/ground-rules.md and shared/platform.md.
"""

import importlib
import warnings

warnings.filterwarnings("ignore")

from _check import check, done  # noqa: E402

broken = []
for module in ["fi.prompt", "fi.datasets", "fi.client", "fi.queues"]:
    try:
        importlib.import_module(module)
    except Exception as exc:  # noqa: BLE001
        broken.append(f"{module}: {type(exc).__name__}")

try:
    from fi.utils.routes import Routes

    for route in ["eval_template_list", "composite_eval_create", "ground_truth_upload", "configure_evaluations"]:
        if not hasattr(Routes, route):
            broken.append(f"Routes.{route} missing")
    for route in ["annotation_queues", "queue_items", "scores"]:
        if not hasattr(Routes, route):
            broken.append(f"Routes.{route} missing")
except Exception as exc:  # noqa: BLE001
    broken.append(f"fi.utils.routes: {type(exc).__name__}")

print("conflict symptoms:", broken or "none")
check("futureagi + agent-learning-kit still conflict (update the ground rules if this fails)", bool(broken))
done()
