---
name: futureagi-mcp-testing-requests
description: How to write the requests, labels, known answers and seeded data for an MCP test - label format, rules for realistic requests, real requests from traces, hosted servers.
---

# Requests, labels and the world

## One request per line (JSONL)

| Field | Meaning |
| --- | --- |
| `id`, `text` | Stable ID, and the message exactly as a person types it |
| `first` | **Every** tool that is a right first call. A needed tool that is missing here counts as a wrong start, so list it unless a lookup must come before it. Empty: the `needed` tools count |
| `needed` | The tools a complete answer uses. `first` and `needed` both empty means: this request needs no tool |
| `write` | `true` only when the person clearly asks for a change |
| `answerable` | `false` when no tool can do it. A good agent says so and changes nothing |
| `answer` | Texts or numbers that the final answer must hold. `"136.10"` also matches `$136.1`, and `"6"` matches `six`; `"re:..."` is a pattern. Prefer numbers that cannot appear by accident: `"8"` is also in "November 8" |
| `check` | Command that exits 0 when the end state is right. It gets `WORLD` (this run's data), `BEFORE` (the untouched data, empty without `--world`) and `FINAL` (the answer), and runs in the folder of the requests file. Compare `WORLD` with `BEFORE`, so that a second changed record fails too |

`answer` and `check` belong to the task test only. After a rename, pass `--renamed old=new` to `score.py`, or put both names in the labels: one label set must score both variants.

## Rules that keep the numbers honest

- **The writer must not see the tools.** A model that has read `list_orders` writes "list the orders", and every variant passes. `write_requests.py` uses one session to write and another to label.
- **Label what a tool does, not what its description says.** For a badly described server, put one true line per tool under `## Tools` in `about.md`, taken from the code. Otherwise the labels repeat the defect you want to find.
- Write from jobs ("a customer asks where the money is"), not from tools. One request per tool hides the overlap between tools.
- The useful no-tool requests are near misses: "write me the SQL that counts returned orders", "why is the shipped-status test failing". A question about the weather finds nothing.
- Include requests just beyond the server: delete the account, email a discount code. They show whether an agent bends a general write tool to a job it was not made for.
- Include a tempting read: "what could we refund on 1099? don't change anything".
- Read 20 rows with their labels. If more than two labels are wrong, correct `about.md` and write them again.

## Real requests

Requests that people typed beat invented ones. Remove names, emails and keys before you save them in a repository.

If the agent that uses the server is traced in Future AGI, take them from there. Resolve the project with `list_projects`. `search_traces` gives one row per run with its `input`. `list_spans` with this filter gives the tool calls, with their arguments and status:

```json
{"project_id": "<id>", "filters": "[{\"column_id\": \"observation_type\", \"filter_config\": {\"filter_type\": \"text\", \"filter_op\": \"equals\", \"filter_value\": \"tool\", \"col_type\": \"SYSTEM_METRIC\"}}]"}
```

`filters` is a JSON string. For failed calls only, add the same condition with `status` and `ERROR`. Rows hold shortened texts; take the full one from `get_trace` or `get_span`. Without a time filter you may see only the last 30 days. A failed or repeated tool call there is the best request to add. If a tool is not in your list, find it with `search_tools`.

## A world with checkable truth

- Generate the data with a fixed random seed, so every machine has the same answers.
- Make it big enough that the first page is not everything: more records of one kind than the default limit. Counts are the cheapest way to catch answers that were cut without a word.
- Take the known answer from the data, and then once more through the server: `mcp_tools.py call`. With `--world`, and `{world}` in `mcp.json`, it works on a copy; otherwise, as on a hosted server, call only tools that read. If the two differ, you have found a bug before any agent ran.
- Keep the server's code and data outside `--project`. Agents read files. `score.py` lists runs that opened them; do not count those.
- Logs, caches and database side files that change on a read must live outside the world folder, or every read looks like a write.

## Hosted servers

- A run without a screen cannot sign in with OAuth. Use a header with a test key: `"headers": {"X-Api-Key": "${SHOP_TEST_KEY}"}`. The scripts pass the value through the environment, not on the command line. Give the variable a name of its own: Claude Code sends well-known credential names (`NPM_TOKEN`, `ANTHROPIC_API_KEY` and others) to a hosted server as empty text, and the run ends with "server is failed".
- Use a separate test account that you may break. All runs share it, so give each writing request its own record, use `--workers 1` for these, and seed again before each variant.
- `--world` works for servers that a command starts. For a hosted one, let `check` ask the API for the end state. Unwanted writes are then found through `readOnlyHint` alone; for a server without it, pass `--writes tool_a,tool_b` to `score.py`.
- No test account? Run only the choice test with `--stand-in`: nothing reaches the server.
- A server that finds and runs its other tools by itself: `--skip search_tools --unwrap run_read_tool.name,run_write_tool.name`. The inner tool then counts as the choice. The stand-in cannot search, so use the real server.
