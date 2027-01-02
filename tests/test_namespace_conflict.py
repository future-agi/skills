"""Canary for the shared `fi` package that the ground rules describe.

Environment: the latest `futureagi` and `agent-learning-kit` in ONE environment (any order).
Up to agent-learning-kit 0.3.8 both wrote the same files under `fi/`, and one side broke. From
0.3.9 on they share none. This test fails when they overlap again or when one of them no longer
imports beside the other, which is the signal to update shared/ground-rules.md and
shared/platform.md.
"""

import importlib
import warnings
from importlib.metadata import files

warnings.filterwarnings("ignore")

from _check import check, done  # noqa: E402

platform_sdk, kit = ({str(path) for path in files(name) or []} for name in ("futureagi", "agent-learning-kit"))
check("both packages list their files", bool(platform_sdk) and bool(kit), (len(platform_sdk), len(kit)))
check("futureagi and agent-learning-kit share no files (0.3.9+)", not platform_sdk & kit, sorted(platform_sdk & kit)[:10])

for module in ["fi.prompt", "fi.datasets", "fi.client", "fi.queues", "fi.evals", "fi.simulate", "fi.opt"]:
    try:
        importlib.import_module(module)
        error = None
    except Exception as exc:  # noqa: BLE001
        error = f"{type(exc).__name__}: {exc}"
    check(f"{module} imports beside the other package", error is None, error)
done()
