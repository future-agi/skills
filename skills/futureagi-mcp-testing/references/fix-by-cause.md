---
name: futureagi-mcp-testing-fixes
description: From what the score shows to the cause and the fix - tool names, descriptions, inputs, errors, answer size, unwanted writes - with the limits of Claude Code and Codex.
---

# From the score to the fix

Read three failed runs before you choose a row. The run file holds every call with its arguments, the start of its answer and the final answer.

| What you see | Usual cause | Fix |
| --- | --- | --- |
| Needed tool -> `no tool`, the agent answers from memory or searches the repository | The name and the server instructions lack the person's words | Name it verb + noun as people say it (`sales_by_month`). Name the jobs in the first lines of the instructions |
| Several tools -> the same wrong one | A catch-all name: `get_data`, `search`, `process` | Name it after what it returns. In both descriptions, one sentence: "for one known order use `get_order`" |
| Two tools swapped, in both directions | They overlap | Merge them, if both only read. Never merge a read with a write |
| `first_choice` good, `first_call_valid` low | An input without a description, a hidden format, an ID where people have a name | Describe each input with one accepted example, use `enum`, and name the tool that returns the ID |
| No error, wrong result | An unknown filter value is ignored, a list is cut in silence, a unit is missing | Refuse unknown values, return `total_count`, put the unit in the field name (`total_usd`) |
| The same call again and again | The error says "invalid" and nothing else | Say what was wrong, what is accepted and which tool helps. Keep it short |
| Many tokens, one tool above about 10 KB per answer | Full records in a list, paging only to count | Short rows, a small default limit, totals. Full detail in a second tool for one record |
| `false_calls` | A vague name fits everything, or the text gives orders ("always call this first") | Name the object. Remove orders to the model |
| Unwanted writes, above all on impossible requests | A general write tool such as `update(id, data)` | One tool per change, typed inputs, unknown fields refused. Set `readOnlyHint` and `destructiveHint` |
| Good in one agent, bad in the other | A client limit, see below. Or one agent works around the defect and pays in tokens | Fix it for the weaker one |
| Every run fails alike | The bench, not the server | Look at `problem` first. "Not logged in" although `claude` works: the key is in the user's settings file, which the runs leave out, so set it in the environment. "server is failed": the key or address of your server |

Fix one cause at a time. Names first, then descriptions, then inputs and errors, then answer size: a tool that is not chosen gains nothing from a better schema.

Wording can be tested before anybody touches the server: copy `tools.json`, change the text, and give the copy to `--stand-in`. Errors, inputs and answer size need the real server and the task test.

## Limits of the clients (checked on 31 December 2026)

| Client | Limit | So |
| --- | --- | --- |
| Claude Code 2.1.358 | At the start the model sees only tool **names** and the server instructions; it loads definitions through its own search. `ENABLE_TOOL_SEARCH=false` loads all of them. Behind a model gateway this was off before 2.1.304 | The name decides. Test the default first |
| Claude Code | Instructions and descriptions loaded at the start are cut at 4,096 characters, descriptions found by search at 16,384. Before 2.1.296 it was 2,048 | Put the words people use in the first sentence. The search matches only the first 4,096 |
| Claude Code | An answer over 25,000 tokens or 50,000 characters goes to a file, and the agent reads that file in further turns | Keep answers far below |
| Codex 0.180.0 | At the start the model sees the server name and the first line of its instructions, cut at 250 characters. No tool names | Name your objects and jobs in that line |
| Codex | An input schema over 5,000 bytes loses **all** input descriptions, without a message | `mcp_tools.py check` shows it |
| Codex | A tool call ends after 60 seconds by default | Return a job ID for long work |

Sources: https://code.claude.com/docs/en/mcp and https://learn.chatgpt.com/docs/extend/mcp. The Codex schema limit is `mcp_servers.<id>.tool_input_schema_max_bytes` in its configuration reference; the 250 characters are not documented and were read from what Codex sends to the model. Clients change these numbers often, so check them again before you build on one.
