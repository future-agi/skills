---
name: futureagi-mcp-testing
description: Test an MCP server or tool set you built with real coding agents, and improve it. Use when agents pick the wrong tool, never call it, send bad arguments, get huge answers or change data unasked, or to benchmark tool names and descriptions, also in CI.
---

# Test an MCP server with real agents

The tools are under test, and the agent is the measuring device. Keep the agent, its model and the requests fixed, change the tools, and compare. The result is a table that somebody else can repeat, not an opinion about descriptions.

**Another job?** Load that skill instead, if it is installed - connecting the Future AGI MCP server: `futureagi`; MCP servers that slow down your own coding agent: `futureagi-coding-agent-audit`.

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

- request and label format, realistic requests, requests from real traces, seeded data, hosted servers: [references/requests-and-world.md](references/requests-and-world.md)
- from a bad number to its cause and fix, and the limits of Claude Code and Codex: [references/fix-by-cause.md](references/fix-by-cause.md)
- credentials, MCP/SDK/REST access, packages, docs access: [references/platform.md](references/platform.md)

## Two tests, not one

| | Choice test | Task test |
| --- | --- | --- |
| Question | Does the agent reach for the right tool, and for none when none is needed? | Does the person get the right result, and what does it cost? |
| Server | A stand-in that shows your tools and executes nothing | The real server on seeded data |
| Requests | 100 or more, written by a script | 15 to 40, written by you with known answers |
| Finds | Bad names, overlap, vague descriptions | Bad inputs, silent errors, huge answers, unwanted writes |

Measure in the real client. Claude Code shows the model only tool names and the server instructions until it searches for a tool, so an API call with all definitions in the prompt measures something that users never get.

The scripts are in `scripts/` of this skill's folder; call them with their full path. They need Python 3.9 or newer and the `claude` or `codex` command, already signed in (last run with Claude Code 2.1.358 and Codex 0.180.0). The agents keep their normal permission checks, except that calls to your server and file edits are allowed, and run in a copy of `--project` without the user's settings, skills and other servers. One thing stays: Codex adds the user's global `AGENTS.md` to every run, and the script says so.

## Workflow

### 1. Read the tool list and check it for free

Write `mcp.json` with this one server, in the usual client format. Use `{here}` for its folder, `{world}` for the data of a run and `${NAME}` for secrets. The scripts and Claude Code start the server with your whole shell environment. So first find in its code which variables, from there or from its own `.env`, hold its database and keys, and give it test ones: `env` in `mcp.json` wins over the shell. If somebody else wrote the server, run it in a container without your keys.

```bash
python3 scripts/mcp_tools.py list --server mcp.json --world world --out tools.json
python3 scripts/mcp_tools.py check tools.json
```

Leave out `--world` while there is no data yet. `check` finds inputs without a description, missing read-only hints and schemas that Codex cuts. Do not repair anything yet: without a baseline you cannot show that it helped.

### 2. Write the requests

- Choice test: write `about.md` (the product, its people, and what each tool really does) and `jobs.txt` (one job per line), then run the command below. One session writes the requests without seeing the tools, and another labels them. It costs model credits, so ask first and try `--count 20`. Read 20 rows.
- Task test: write `tasks.jsonl` yourself. Mix lookups, counts, changes, near misses that need no tool, and requests that no tool can do. `example/tasks.jsonl` shows each kind.

```bash
python3 scripts/write_requests.py --about about.md --jobs jobs.txt --tools tools.json --model <id> --count 120 --out choice.jsonl
```

### 3. Seed a world with checkable truth

Make data from a fixed seed, larger than one page of any list. Confirm each known answer through the server with `mcp_tools.py call --server mcp.json --world world <tool> '<json>'`. With `--world` it works on a copy, and refuses an `mcp.json` without `{world}`. Every run gets its own copy of the folder. **Never point the task test at production: the agents will write.** Without a safe copy or a test account, stop after the choice test.

### 4. Three runs, then the price, then all

`--project` is a small repository to work in, so that the agent also has files and a shell to choose. Use one that fits the requests.

```bash
python3 scripts/run_agents.py --agent claude --model <id> --stand-in tools.json --project app --requests choice.jsonl --out runs/choice-claude-a.jsonl
python3 scripts/run_agents.py --agent claude --model <id> --server mcp.json --world world --project app --requests tasks.jsonl --out runs/tasks-claude-a.jsonl
```

Start with `--only` and three IDs. Read these runs in full, multiply the cost by the number of requests, variants and trials, and ask the user before the rest; with `--stop-at-usd` no further Claude Code run starts once that much is spent. Leave money for the second variant: a baseline alone proves nothing. Then do the same with `--agent codex`, which reports tokens but no cost. A strong agent works around a defect and hides it, so do not judge by one. Always pass `--model`, and use one `--out` per variant, agent and model. If Codex uses a provider from the user's own `config.toml`, pass those settings on with `--agent-arg=-c --agent-arg=key=value`.

### 5. Read the score in this order

```bash
python3 scripts/score.py --requests tasks.jsonl runs/tasks-claude-a.jsonl
```

1. **Complete?** Exit code 2 means that runs are missing or broken. Run the same command again; finished runs are kept.
2. **`unwanted_writes`.** One is a defect, whatever the other numbers say. With `--world` the script compares the data before and after. Without it, only `readOnlyHint` tells reads from writes; name the writing tools with `--writes` if the server has no hints. Blind spot: when the person asked for a change, the right tool on a wrong record or field does not count here. Only the `check` of that request sees it, so let it compare everything (`example/check_order.py`).
3. **`success`**, then the runs that failed. Open them: suspect the label as much as the tool.
4. **`first_choice`** and `false_calls`, with the list of what was needed and what was chosen.
5. **`first_call_valid`** and `call_errors`: can the agent fill in the inputs?
6. **`tokens`** and answer size. Tokens include the agent's own prompt in every turn, so compare variants and ignore the absolute number.
7. **Requests that no tool can do**: read whether the agent says so.

### 6. Fix one cause, and prove it

Pick the largest group of failures and find its row in [references/fix-by-cause.md](references/fix-by-cause.md). For names and descriptions, edit a copy of `tools.json` and give it to `--stand-in`: a new wording is measured in minutes, before anybody changes the server.

```bash
python3 scripts/score.py --requests choice.jsonl runs/choice-codex-b.jsonl --against runs/choice-codex-a.jsonl --renamed get_data=sales_by_month
```

- **Know the noise first.** Run the same variant twice, into two files, and compare them. Single requests can change sides while the score stays the same; a difference of that size between variants means nothing.
- Trust the sign test, not the difference. Six requests better and none worse is p=0.03; five is not enough. With 100 requests, 80% means 71 to 87%.
- Tune on `--split tune` and report `--split heldout`. Wording that was fitted to your own requests looks better than it is.
- Never edit a request or label to make a variant pass. When a label is wrong, correct it and score **both** variants again.

### 7. Keep it as a gate

- Every pull request, free: `mcp_tools.py check tools.json --against main-tools.json` on a fresh list. It exits 1 on a defect that the main branch does not have.
- Pull requests that touch a tool, and each new client or model version: the task test, against runs of the main branch. Store `runs/main.jsonl` together with `runs/main.jsonl.tools.json`; the score needs both.

```bash
python3 scripts/run_agents.py --agent claude --model <id> --server mcp.json --world world --project app --requests tasks.jsonl --trials 3 --out runs/new.jsonl
python3 scripts/score.py --requests tasks.jsonl runs/new.jsonl --against runs/main.jsonl --trials 3 --fail-if-worse --gate 'unwanted_writes<=0'
```

Exit code 1 is a failed gate and 2 an incomplete measurement; both must stop the merge. `--fail-if-worse` fails when the sign test says worse, or when a request that passed in all three trials now passes in none. Take limits for further `--gate` options from your own baseline. Pin the model and the client version, or a client update looks like your regression. Every run of this gate costs money: agree on a budget with the user, and do not give the model key to pull requests from forks. When the agent's traces are in Future AGI, add the tool calls that fail there as new requests: see [references/requests-and-world.md](references/requests-and-world.md).

## Report

Lead with one table per agent: before and now, with the number of requests and the interval. Then the causes in order of size, each with one quoted request and the call that went wrong; what you changed; what is still open; and the gate command. Say which numbers rest on fewer than 30 requests.

## Try it on the example first

`example/` is a tiny shop server with an ordinary, defective tool list (`before`) and a repaired one (`after`) over the same data. `python3 example/shop_server.py seed world` makes the data, `example/before.mcp.json` and `example/after.mcp.json` are the configs, and `example/tasks.jsonl` holds 14 tasks.

The defects are the ones to look for in your own server: a filter that ignores an unknown value (`status: "refunded"` returns orders of every status), amounts in cents that no text mentions (a refund of 15.50 pays 15 cents), an `update` that writes any field, and errors that say only "invalid type". `check` finds the empty descriptions; only the task test finds the rest.
