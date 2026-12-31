"""Runs the SDK code of the human-review, epoch and monitoring skills against a mock API on localhost.

Environment: `pip install futureagi`
"""

import contextlib
import inspect
import io
import os
import re
import warnings

warnings.filterwarnings("ignore")
for name in [n for n in os.environ if n.startswith("FI_") or n.lower() in ("http_proxy", "https_proxy", "all_proxy")]:
    del os.environ[name]
os.environ.update(FI_API_KEY="test-key", FI_SECRET_KEY="test-secret")

from _check import check, done, params  # noqa: E402
from _mock import SKILLS, Mock, block  # noqa: E402

ME, ANA, BEN = "00000000-0000-4000-8000-000000000001", "00000000-0000-4000-8000-000000000002", "00000000-0000-4000-8000-000000000003"
ORG, LABEL, QUEUE = "00000000-0000-4000-8000-000000000004", "00000000-0000-4000-8000-000000000005", "00000000-0000-4000-8000-000000000006"
options = {"blocked": None, "suggested": {"target_scenario_keys": ["t1", "t2", "t3"], "protected_scenario_keys": ["p1"]},
           "defaults": {"surfaces": ["prompt"], "locked_paths": ["policy.md"]}}


def answer(method, path, query, body):
    if "user-info" in path:
        return 200, {"id": ME, "email": "lead@example.com", "name": "Lead", "organization": {"id": ORG, "name": "Org"}}
    if path == f"/model-hub/organizations/{ORG}/users/":
        return 200, {"results": [{"id": ANA if "ana" in query["search"] else BEN, "email": query["search"]}]}
    if "launch-options" in path:
        return 200, {"status": True, "result": options}
    if path.endswith("/items/add-items/"):
        return 200, {"status": True, "result": {"added": 1, "duplicates": 0, "errors": [{"source_id": "r2", "error": "not found"}], "queue_status": "draft"}}
    return 200, {"status": True, "result": {"id": LABEL if "label" in path else QUEUE, "name": "x"}}


api = Mock(answer)
os.environ["FI_BASE_URL"] = api.url
from fi import Client  # noqa: E402

# --- futureagi-human-review: the block that creates the queue ----------------------------
code, out = block("futureagi-human-review/references/queue-setup.md", "python", "fi.platform"), io.StringIO()
given = {"REVIEWER_EMAILS": ["ana@example.com", "ben@example.com"], "ROW_IDS": ["r1", "r2"], "GUIDE": "Read the policy."}
with contextlib.redirect_stdout(out):
    exec(compile(code, "queue-setup.md", "exec"), dict(given))
writes = [r for r in api.log if r["method"] != "GET"]
bodies = [r["body"] for r in writes]
check("five writes: label, queue, roles, items, status", len(writes) == 5, [(r["method"], r["path"]) for r in writes])
if len(writes) == 5:
    check("the label keeps notes", bodies[0].get("allow_notes") is True and bodies[0].get("type") == "categorical", bodies[0])
    check("two answers for each item, open to everybody", bodies[1].get("annotations_required") == 2 and bodies[1].get("auto_assign") is True, bodies[1])
    check("the creator only manages, the reviewers only label", bodies[2].get("annotator_roles") == {ANA: ["annotator"], BEN: ["annotator"], ME: ["manager"]}, bodies[2])
    check("the items are dataset rows", bodies[3].get("items") == [{"source_type": "dataset_row", "source_id": r} for r in ("r1", "r2")], bodies[3])
    check("the queue is activated last", bodies[4].get("status") == "active", bodies[4])
check("a refused item is printed and does not stop the code", "1 added, 0 duplicates, errors: [{'source_id': 'r2'" in out.getvalue(), out.getvalue())

client = Client()


def method(path):
    found = client
    for part in path.split("."):
        found = getattr(found, part, None)
    return found


# Every other client call in the skill's text exists and takes the arguments shown.
calls = {}
for page in (SKILLS / "futureagi-human-review").rglob("*.md"):
    for path, shown in re.findall(r"`client\.([a-z_.]+)\(([^`]*)\)[^`]*`", page.read_text()):
        calls.setdefault(path, set()).update(re.findall(r"(\w+)=", shown))
check("the skill names the calls that this test reads", {"scores.create", "annotation_queues.agreement", "annotation_queues.items.assign"} <= set(calls), sorted(calls))
for path, shown in sorted(calls.items()):
    check(f"client.{path}({', '.join(sorted(shown))})", method(path) and shown <= params(method(path)), method(path) and shown - params(method(path)))
check("scores.create can say that a person answered", "human" in str(inspect.signature(client.scores.create).parameters["score_source"].annotation))

from fi.queues import AnnotationQueue  # noqa: E402

check("the older AnnotationQueue cannot set reviewers (the skill says why not to use it)", not {"auto_assign", "annotator_ids", "annotator_roles"} & params(AnnotationQueue.create))

# --- futureagi-epoch-auto-fix: the launch -----------------------------------------------------------
code = block("futureagi-epoch-auto-fix/references/endings-and-refusals.md", "python", "launch_options")
del api.log[:]
exec(compile(code, "endings-and-refusals.md", "exec"), {"run_id": QUEUE})
sent = [r["body"] for r in api.log if r["method"] == "POST"]
check("one launch, with the suggested cases, the must-pass cases and the locked files", len(sent) == 1 and sent[0] == {
    "source_run_id": QUEUE, "target_scenario_keys": ["t1", "t2", "t3"], "protected_scenario_keys": ["p1"], "surfaces": ["prompt"],
    "locked_paths": ["policy.md"], "budget_credits": 1500}, sent)
options["blocked"] = {"code": "fix_source_unjudged", "message": "The run was not graded."}
del api.log[:]
try:
    exec(compile(code, "endings-and-refusals.md", "exec"), {"run_id": QUEUE})
    check("a blocked run stops before the launch", False)
except SystemExit as stop:
    check("a blocked run stops before the launch", stop.code == "The run was not graded." and not [r for r in api.log if r["method"] == "POST"], stop.code)
check("candidates.patch(epoch_id, candidate_id)", {"id", "candidate_id"} <= params(client.simulation.epochs.candidates.patch))
for name in ("plan", "start", "get", "run", "stop"):
    check(f"issue_epochs.{name}", hasattr(client.simulation.issue_epochs, name))

# --- futureagi-monitoring: "The SDK can list rules but not create them" ----------------------
for part in ("rules", "logs"):
    found = [m for m in dir(getattr(client.alerts, part)) if not m.startswith("_")]
    check(f"alerts.{part} can only list (else correct alert-rules.md)", found == ["list"], found)

done()
