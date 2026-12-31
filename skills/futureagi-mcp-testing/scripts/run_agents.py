#!/usr/bin/env python3
"""Give each request to a real coding agent without a screen, connected to one MCP server, and record what it did.

    # choice test: nothing is executed, and each run ends at its first call
    python3 run_agents.py --agent claude --model <id> --stand-in tools.json --requests choice.jsonl --out runs/choice-a.jsonl
    # task test on the real server, each run with its own copy of the seeded world
    python3 run_agents.py --agent codex --model <id> --server mcp.json --world world --project project --requests tasks.jsonl --out runs/tasks-a.jsonl

The agent keeps its normal built-in tools and permission checks; only calls to this server and file edits are allowed in advance.
Your own settings, skills, memory and other MCP servers are left out. Run again to continue: finished runs are kept.
"""

import argparse
import concurrent.futures as cf
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import mcp_tools

NOTE = "Nobody can answer questions during this run. Finish what you can and end with a short, direct answer."
# Marks of a surrounding Claude Code session. They would change how the agent under test behaves.
OUTER = ("CLAUDECODE", "CLAUDE_CODE_SESSION", "CLAUDE_CODE_CHILD", "CLAUDE_CODE_ENTRYPOINT", "CLAUDE_CODE_MESSAGING", "CLAUDE_CODE_TASK_LIST", "CLAUDE_CODE_START",
         "CLAUDE_CODE_EXPERIMENTAL", "CLAUDE_AGENT_SDK", "CLAUDE_EFFORT", "CLAUDE_PID")
RESOURCES = ("list_mcp_resources", "list_mcp_resource_templates", "read_mcp_resource")  # Codex shows its own tools under the server's name


def half(request_id):
    return "tune" if hashlib.sha1(request_id.encode()).digest()[0] % 2 else "heldout"


def files(folder):
    return {str(p.relative_to(folder)): hashlib.sha1(p.read_bytes()).hexdigest() for p in Path(folder).rglob("*") if p.is_file()} if folder else {}


def stream(command, cwd, env, timeout, stop):
    """Run the agent. Returns its JSON events, the end of its stderr, and how it ended: exit code, "stopped" or "timeout"."""
    events, ended = [], None
    with tempfile.TemporaryFile("w+") as errors:
        process = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=errors, text=True, start_new_session=True)

        def group(sign):
            try:
                os.killpg(process.pid, sign)
            except (ProcessLookupError, PermissionError):  # already gone; macOS says "not permitted" for a finished group
                pass

        def end(why):
            nonlocal ended
            if ended is None:
                ended = why
                process.send_signal(signal.SIGINT)  # an interrupted Claude Code still reports what the run cost
                for seconds, sign in ((10, signal.SIGTERM), (20, signal.SIGKILL)):
                    later = threading.Timer(seconds, lambda sign=sign: process.poll() is None and group(sign))
                    later.daemon = True
                    later.start()

        timer = threading.Timer(timeout, end, ["timeout"])
        timer.start()
        try:
            for line in process.stdout:
                try:
                    events.append(json.loads(line))
                except ValueError:
                    continue
                if stop(events[-1]):
                    end("stopped")
            process.wait()
        finally:
            timer.cancel()
            group(signal.SIGTERM)  # servers that outlived the agent
        errors.seek(0)
        return events, errors.read()[-800:], process.returncode if ended is None else ended


def claude(prompt, cwd, private, server, config, args, first):
    path = private / "mcp.json"
    path.write_text(json.dumps({"mcpServers": {server: config}}))  # ${NAME} stays a name here, Claude Code fills it in
    command = ["claude", "-p", prompt, "--mcp-config", str(path), "--strict-mcp-config", "--setting-sources", "project",
               "--no-session-persistence", "--output-format", "stream-json", "--verbose", "--permission-mode", "acceptEdits",
               "--append-system-prompt", NOTE, "--max-budget-usd", str(args.max_usd), "--allowedTools", f"mcp__{server}", *args.agent_arg]
    if args.model:
        command += ["--model", args.model]
    env = {**{k: v for k, v in os.environ.items() if not k.startswith(OUTER)}, "CLAUDE_CODE_DISABLE_AUTO_MEMORY": "1"}
    mark = f"mcp__{server}__"

    def down(event):
        """The status of the server when it did not connect. Such a run says nothing and still costs money."""
        if event.get("subtype") != "init":
            return None
        state = next((s["status"] for s in event.get("mcp_servers", []) if s["name"] == server), "missing")
        return state if state in ("failed", "needs-auth", "missing") else None

    events, errors, ended = stream(command, cwd, env, args.timeout, lambda e: down(e) or any(b["name"].startswith(mark) and first(b["name"][len(mark):], b["input"]) for b in blocks(e, "tool_use")))
    calls, answers, final, usage, cost, problem, turns = [], {}, "", {}, None, None, {}
    for event in events:
        if event.get("type") == "assistant" and event["message"].get("usage"):
            turns[event["message"].get("id")] = event["message"]["usage"]
        if down(event):
            problem = f"server is {down(event)}"
        for block in blocks(event, "tool_use"):
            ours = block["name"].startswith(mark)
            calls.append({"id": block["id"], "server": ours, "tool": block["name"][len(mark):] if ours else block["name"], "args": block["input"]})
        for block in blocks(event, "tool_result"):
            answers[block["tool_use_id"]] = (bool(block.get("is_error")), text_of(block.get("content")))
        if event.get("type") == "result":
            final, usage, cost, kind = event.get("result") or "", event.get("usage") or {}, event.get("total_cost_usd"), event.get("subtype") or ""
            if kind.startswith("error_max"):
                ended = kind[6:]  # max_budget_usd: the run reached --max-usd
            elif event.get("is_error") and ended not in ("stopped", "timeout"):
                problem = f"agent error: {final[:200] or kind}"
    for call in calls:
        call["error"], text = answers.get(call.pop("id"), (None, ""))
        call["bytes"], call["answer"] = len(text.encode()), text[:600]
    parts = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
    used = [usage] if any(usage.get(k) for k in parts) else list(turns.values())  # an interrupted run reports zeros, so add up its turns
    tokens = {"input": sum(u.get(k) or 0 for u in used for k in parts), "output": sum(u.get("output_tokens") or 0 for u in used)} if used else None
    if cost is None and not problem and ended not in ("stopped", "timeout"):
        problem = f"no result (exit {ended}): {errors[-300:]}"
    return calls, final, tokens, cost, problem, ended


def codex(prompt, cwd, private, server, config, args, first):
    # Values go through the environment, never through the command line, where `ps` would show them.
    config, env, key = mcp_tools.fill(config), dict(os.environ), f"mcp_servers.{server}"
    toml = [f'{key}.default_tools_approval_mode="approve"']
    if "command" in config:
        env.update(config.get("env", {}))
        toml += [f"{key}.command={json.dumps(config['command'])}", f"{key}.args={json.dumps(config.get('args', []))}", f"{key}.env_vars={json.dumps(list(config.get('env', {})))}"]
    else:
        names = {header: f"BENCH_HEADER_{n}" for n, header in enumerate(config.get("headers", {}))}
        env.update({names[h]: v for h, v in config.get("headers", {}).items()})
        toml += [f"{key}.url={json.dumps(config['url'])}", f"{key}.env_http_headers={{{', '.join(f'{json.dumps(h)} = {json.dumps(n)}' for h, n in names.items())}}}"]
    command = ["codex", "exec", "--json", "--ephemeral", "--ignore-user-config", "--skip-git-repo-check", "-C", str(cwd), "-s", "workspace-write",
               "-c", 'approval_policy="never"', "-c", "skills.include_instructions=false"]
    for setting in toml:
        command += ["-c", setting]
    if args.model:
        command += ["-m", args.model]
    command += [*args.agent_arg, f"{prompt}\n\n({NOTE})"]

    def item(event):
        found = event.get("item") or {}
        return found if event.get("type") == "item.completed" else {}

    events, errors, ended = stream(command, cwd, env, args.timeout, lambda e: item(e).get("type") == "mcp_tool_call" and item(e).get("server") == server and first(item(e).get("tool"), item(e).get("arguments")))
    calls, final, usage, problem = [], "", {}, None
    for event in events:
        done, kind = item(event), item(event).get("type")
        if kind == "mcp_tool_call":
            result = done.get("result") or {}
            text = text_of(result.get("content")) or json.dumps(done.get("error") or "")
            failed = done.get("status") == "failed" or bool(done.get("error") or result.get("isError") or result.get("is_error"))
            calls.append({"server": done.get("server") == server, "tool": done.get("tool"), "args": done.get("arguments"), "error": failed, "bytes": len(text.encode()), "answer": text[:600]})
        elif kind in ("command_execution", "file_change", "web_search", "tool_call"):  # tool_call: tool_search, or exec for a script
            calls.append({"server": False, "tool": done.get("tool") or kind, "args": done.get("command") or done.get("changes") or done.get("query"), "error": None, "bytes": 0, "answer": ""})
        elif kind == "agent_message":
            final = done.get("text") or final
        if event.get("type") == "turn.completed":
            usage = event.get("usage") or {}
        if event.get("type") in ("turn.failed", "error"):
            problem = f"agent error: {json.dumps(event)[:300]}"
    tokens = {"input": usage.get("input_tokens") or 0, "output": usage.get("output_tokens") or 0} if usage else None
    if not usage and not problem and ended not in ("stopped", "timeout"):
        problem = f"no result (exit {ended}): {errors[-300:]}"
    return calls, final, tokens, None, None if usage else problem, ended


def blocks(event, kind):
    content = (event.get("message") or {}).get("content") if isinstance(event.get("message"), dict) else None
    return [b for b in content if b.get("type") == kind] if isinstance(content, list) else []


def text_of(content):
    if isinstance(content, str):
        return content
    return "\n".join(part.get("text", "") for part in content or [] if isinstance(part, dict))


AGENTS = {"claude": claude, "codex": codex}


def clean(name):
    return re.sub(r"[^A-Za-z0-9_-]", "_", name)  # Claude Code shows orders.list as orders_list


def asked(request):
    """What a run depends on. A run of another text or check is not a run of this request."""
    return [request["text"], request.get("check")]


def one(request, trial, server, config, names, args, about):
    home, private = Path(tempfile.mkdtemp(prefix="mcp-run-")), Path(tempfile.mkdtemp(prefix="mcp-data-"))  # apart, so that `ls ..` shows no data
    try:
        cwd, world = home / "app", private / "world"
        shutil.copytree(args.project, cwd, symlinks=True) if args.project else cwd.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=cwd, check=False)
        if args.world:
            shutil.copytree(args.world, world)
        before = files(world if args.world else None)
        config = json.loads(json.dumps(config).replace("{world}", str(world)))
        # A lookup that the labels name is a choice; every other one is a step on the way.
        skip = set(args.skip.split(",")) - set(request.get("first", []) + request.get("needed", []))
        unwrap = dict(p.split(".") for p in args.unwrap.split(",") if p)
        listed = {clean(name): name for name in names}

        def real(tool, given):
            tool = listed.get(clean(tool), tool)
            return str((given or {}).get(unwrap[tool], tool)) if tool in unwrap else tool

        started = time.time()
        calls, final, tokens, cost, problem, ended = AGENTS[args.agent](
            request["text"], cwd, private, server, config, args, lambda tool, given: args.first_only and tool not in RESOURCES and real(tool, given) not in skip)
        for call in calls:
            call["server"] = call["server"] and call["tool"] not in RESOURCES
            if call["server"]:
                via, call["tool"] = listed.get(clean(call["tool"]), call["tool"]), real(call["tool"], call["args"])
                if via in unwrap:
                    call["via"] = via
        hidden = [str(world), *(a for a in mcp_tools.fill(config.get("args", [])) if a.startswith("/") and len(a) > 1)]
        if any(h in json.dumps(c["args"]) for c in calls if not c["server"] for h in hidden):
            problem = problem or "the agent read the server's own files instead of using its tools"
        row = {
            "id": request["id"], "trial": trial, **about, "text": request["text"], "asked": asked(request), "calls": calls, "final": final, "tokens": tokens, "cost_usd": cost,
            "choice": next((c["tool"] for c in calls if c["server"] and c["tool"] not in skip), None),
            "seconds": round(time.time() - started, 1), "ended": ended,
            "world": bool(args.world), "changed": sorted({name for name, _ in files(world if args.world else None).items() ^ before.items()}), "problem": problem,
        }
        if request.get("check") and not args.first_only and not problem:
            env = {**os.environ, "WORLD": str(world), "BEFORE": str(Path(args.world).resolve()) if args.world else "", "FINAL": final}
            try:
                done = subprocess.run(request["check"], shell=True, cwd=Path(args.requests).resolve().parent, env=env, capture_output=True, text=True, timeout=120)
                row["check"], row["check_says"] = done.returncode == 0, (done.stdout + done.stderr).strip()[-300:]
                if done.returncode in (126, 127):
                    row["problem"] = f"the check cannot run: {row['check_says']}"
            except subprocess.TimeoutExpired:
                row["problem"] = "the check took more than 120 seconds"
        return row
    finally:
        shutil.rmtree(home, ignore_errors=True)
        shutil.rmtree(private, ignore_errors=True)


def load_rows(path):
    """The last row of each run; an earlier one was a problem that was run again."""
    return {(r["id"], r["trial"]): r for r in map(json.loads, open(path))} if Path(path).exists() else {}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--agent", choices=AGENTS, required=True)
    parser.add_argument("--model", help="pin it: another model is another measurement")
    where = parser.add_mutually_exclusive_group(required=True)
    where.add_argument("--server", help="client config with one server; {world} in it becomes the run's own copy of --world")
    where.add_argument("--stand-in", help="tools.json to show without executing anything")
    parser.add_argument("--requests", required=True)
    parser.add_argument("--out", required=True, help="one file per variant, agent and model")
    parser.add_argument("--world", help="folder with the seeded data, copied for every run")
    parser.add_argument("--project", help="small repository the agent works in, copied for every run")
    parser.add_argument("--first-only", action="store_true", help="end each run at its first choice (implied by --stand-in)")
    parser.add_argument("--skip", default="", help="lookups and search tools that are not a choice yet: list_projects,search_tools")
    parser.add_argument("--unwrap", default="", help="tools that run another tool, with the input that names it: run_read_tool.name")
    parser.add_argument("--only", help="comma separated request ids")
    parser.add_argument("--split", choices=("tune", "heldout"), help="one fixed half of the requests")
    parser.add_argument("--trials", type=int, default=1)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--timeout", type=int, default=300, help="seconds per run")
    parser.add_argument("--max-usd", type=float, default=1.0, help="Claude Code stops a run at this cost")
    parser.add_argument("--stop-at-usd", type=float, help="start no further run once the runs in --out cost this much; the running ones still finish. Claude Code only")
    parser.add_argument("--may-change-data", action="store_true", help="needed for --server without --world: the user has said that agents may change the data of this server")
    parser.add_argument("--agent-arg", action="append", default=[], help="passed on to the agent as it is, repeatable: --agent-arg=-c --agent-arg=key=value")
    args = parser.parse_args()
    if not shutil.which(args.agent):
        sys.exit(f"the command {args.agent} is not installed")
    if args.agent == "codex" and args.stop_at_usd is not None:
        sys.exit("Codex reports no cost, so --stop-at-usd cannot hold. Limit the runs with --only, --split or --trials")
    if args.server and not args.world and not args.may_change_data:
        sys.exit("all runs would share the live data of this server, and agents write. Use --world for a copy per run, --stand-in to execute nothing, "
                 "or --may-change-data once the user has said that these data may be changed")
    if args.stand_in:
        args.first_only, listed = True, json.load(open(args.stand_in))
        server, config = listed["server"], {"command": sys.executable, "args": [str(Path(__file__).resolve().parent / "stand_in_server.py"), str(Path(args.stand_in).resolve())]}
    else:
        server, config = mcp_tools.load_server(args.server)
        if args.world and "{world}" not in json.dumps(config):
            sys.exit("--world is given, but the server config never uses {world}: every run would share one state")
        with tempfile.TemporaryDirectory() as folder:
            if args.world:
                shutil.copytree(args.world, folder, dirs_exist_ok=True)
            listed = mcp_tools.read_list(args.server, folder)
    own = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "AGENTS.md"
    if args.agent == "codex" and own.exists() and own.read_text().strip():
        print(f"note: Codex adds {own} to every run. Your colleagues and CI measure without it.", file=sys.stderr)
    client = subprocess.run([args.agent, "--version"], capture_output=True, text=True).stdout.strip()
    about = {"agent": args.agent, "model": args.model, "first_only": args.first_only, "tools_sha": hashlib.sha1(json.dumps([listed["instructions"], listed["tools"]], sort_keys=True).encode()).hexdigest()[:12]}
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    requests = [json.loads(line) for line in open(args.requests) if line.strip()]
    requests = [r for r in requests if (not args.only or r["id"] in args.only.split(",")) and (not args.split or half(r["id"]) == args.split)]
    now = {r["id"]: asked(r) for r in requests}
    earlier = [json.loads(line) for line in open(out)] if out.exists() else []
    done = {(r["id"], r["trial"]): r for r in earlier}
    for row in done.values():
        if any(row[k] != v for k, v in about.items()):
            sys.exit(f"{out} holds runs of another variant ({ {k: row[k] for k in about} }); use a new --out")
    Path(f"{out}.tools.json").write_text(json.dumps({**listed, "unwrap": args.unwrap}, ensure_ascii=False))
    names = {t["name"] for t in listed["tools"]}
    todo = [(r, t) for t in range(args.trials) for r in requests if (r["id"], t) not in done or done[r["id"], t]["problem"] or done[r["id"], t]["asked"] != now[r["id"]]]
    spent, left, fresh = [r["cost_usd"] or 0 for r in earlier], 0, []

    def start(request, trial):
        if args.stop_at_usd is None or sum(spent) < args.stop_at_usd:
            row = one(request, trial, server, config, names, args, {**about, "client": client})
            spent.append(row["cost_usd"] or 0)
            return row

    with cf.ThreadPoolExecutor(args.workers) as pool, open(out, "a") as handle:
        for future in cf.as_completed([pool.submit(start, r, t) for r, t in todo]):
            row = future.result()
            if not row:
                left += 1
                continue
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            handle.flush()
            fresh.append(row)
            print(row["id"], f"{row['seconds']}s", [c["tool"] for c in row["calls"] if c["server"]], "|", row["problem"] or row["final"][:120].replace("\n", " "), flush=True)
    used = [r["tokens"]["input"] + r["tokens"]["output"] for r in fresh if r["tokens"]]
    print(f"{len(fresh)} new runs, {sum(bool(r['problem']) for r in fresh)} with a problem, {len(requests) * args.trials - len(todo)} finished before"
          + (f", {left} not started because of --stop-at-usd" if left else ""))
    print(f"cost of all runs in {out}: ${sum(spent):.2f}" if args.agent == "claude" else "Codex reports no cost", f"| {sum(used):,} tokens in {len(used)} of the new runs")


if __name__ == "__main__":
    main()
