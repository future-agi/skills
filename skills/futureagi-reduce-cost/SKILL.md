---
name: futureagi-reduce-cost
description: Make an LLM app cheaper or faster with Future AGI and prove that quality held. Use when the bill, token use or latency is too high, to try a smaller model, for prompt or semantic caching, or for what retries, loops and failed requests waste.
---

# Cut LLM cost and latency

You lower what one **good answer** costs, not what one call costs. A cheaper call that runs twice, needs another turn or gives a wrong answer saves nothing. The result is a table that the user can check: every change, its measured saving, and the quality before and after.

**Another job?** Load that skill instead, if it is installed - one cost or latency number, or a ranking of customers or models: `futureagi-sql-analytics`; a sudden spike: `futureagi-investigate`; a cost dashboard or alert: `futureagi-monitoring`; the cost of your own Claude Code or Codex: `futureagi-coding-agent-audit`.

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

- tested queries for where money and time go - calls counted twice, spend by model, step, user, trace and session, loops, failed requests, prompt-cache share, cut-off answers, gateway-only apps: [references/spend-queries.md](references/spend-queries.md)
- tested queries for whether a change paid off - per day, per conversation, per good answer, two variants at once: [references/before-after.md](references/before-after.md)
- how to do each fix and check it - retries, prompt caching, batch, shorter prompts, faster answers, cheap-first routing, response and semantic cache, fallbacks, budgets: [references/fixes.md](references/fixes.md)
- credentials, MCP/SDK/REST access, packages, docs access: [references/platform.md](references/platform.md)

If a tool named here is not in your list, find it with `search_tools`.

## Enter where the question is

- "Is prompt caching working?": query 2, per day. Then the prompt-caching part of the fixes.
- "Did the switch save money?", "is it slower or worse now?": the first table below, then step 5.
- "Can we use a cheaper model?": the baseline of that one step, then step 4.
- "How much do retries, loops or failures cost?": query 1 (a double count looks like retries), then sections 5 and 6. Retries inside an SDK don't show in traces: read the first part of the fixes.
- "Make it cheaper" or "make it faster": all steps, in order.

## Workflow

### 1. Take the baseline, and check that the cost is real

Work on one project (`list_projects`) and the last 7 full days that have traffic. Ask only what the data can't tell you: is the goal cost, speed or both, and which quality score must not fall, and by how much.

Rule out these errors **before** you record or rank anything. None of them shows an error message. Query numbers point to [references/spend-queries.md](references/spend-queries.md), letters to [references/before-after.md](references/before-after.md):

| Error | How you see it | What to do |
| --- | --- | --- |
| One call counted twice | Query 1: an agent span repeats the total of its calls (Pydantic AI, `invoke_agent`), or two instrumentors record one call (LangChain and OpenAI). The sum can be exactly double | Put the name of the extra span into the marked place of every query. If two instrumentors cause it, remove one (the `futureagi-tracing` skill) |
| Calls are missing | No query shows it. Compare the number of calls with the provider's usage page, and check the installed version: traceAI-anthropic up to 0.1.14 records only `messages.create`, so `messages.stream()`, `messages.parse()` and `beta.messages` leave no span | Upgrade to traceAI-anthropic 0.1.15 or later. For the days before the upgrade every total is too low, so take the baseline after it |
| Free is not free | Query 2: `calls_at_zero` | The model has no price here. Price the tokens yourself for this analysis. For later spans, the user adds a [custom model price](https://docs.futureagi.com/docs/evaluation/guides/custom-models): the name must match exactly, the form wants the provider's credentials and sends a test request, and new spans normally get the price at once, at worst after a day |
| Cached tokens at full price | Query 2: `cached_input_share` above 0 | Unless the app sends its own cost, traces price all input at the full rate, so prompt caching never shows up as lower cost there. Correct it with the formula in [references/fixes.md](references/fixes.md) |
| The price is wrong | Query 2: tokens × the provider's current price is far from the recorded cost | Fix the custom price, or rank by tokens × the real price |
| Streamed calls look free | Query 6: `ok_without_tokens` | The usage was not recorded. For OpenAI, send `stream_options={"include_usage": True}`; until then the traces show too little |
| Failures look free | Query 6: `failed` | A failed model call has no tokens and no cost in a trace, although a timeout can be billed. Only the invoice shows it |

Then record the baseline with query A: cost, model calls, p50 and p95 time and errors **per trace**, and the quality score. If nothing scores quality yet, say so now: without a score you can prove that it got cheaper, not that it stayed good.

Which cost to trust, best first: the provider's invoice, the gateway's request cost (`get_gateway_analytics`, with `start` and `end`), the trace cost. Use traces to find the step and the invoice to state the saving. Say which one you quote. Gateway traffic belongs to the organization's default workspace, so zeros can mean that you're connected to another one.

### 2. Find where the money goes

Split by model (query 2), then step (4), then trace, conversation or user (5), until one line explains a large part. Open three of the most expensive traces and one ordinary trace with `get_trace`, and compare them call by call. For a chat, also read two whole conversations with `get_session`. Put dollars on each thing you find. The ones that are easy to miss:

- turns that do no work: "let me check that", then the user has to write again; or a model call to answer "thanks"
- a tool that fails or returns nothing and is asked again (loops: query 5; money spent on requests that failed: query 6)
- old tool results that are sent again with every turn
- a long fixed prompt with `cached_input_share` 0
- a high share of reasoning tokens on a step with a short, closed answer

For speed, use query 6. Calls that wait for each other without needing to (tools, retrievals, independent model calls) are usually the biggest gain, and running them at the same time costs nothing. It shows only in the time per trace (query A), not in the time per call. After that, output length matters most.

### 3. Choose the fixes in this order

Start with the ones that can't change an answer. Saving = monthly cost of the calls it touches × the part that goes away. Show the table with dollars, and get a yes before you change code or settings.

| Order | Fix | Take it when | Can answers change? |
| --- | --- | --- | --- |
| 1 | Stop loops, duplicate calls, stacked retries and turns that do no work | queries 1 and 5, the traces or the conversations show them | No, but removing a turn can |
| 2 | Provider prompt caching: fixed text first, changing text last | the same long prefix comes back within minutes | No |
| 3 | Batch API, about half price | nobody waits for the result | No |
| 4 | Send less: history, tool results, chunks, tool definitions | input is most of the cost | Yes |
| 5 | Write less: shorter format, lower reasoning effort | output is most of the cost | Yes |
| 6 | Smaller model for one step | the step is simple and frequent | Yes |
| 7 | Response cache, in the app or in a self-hosted gateway (off on the hosted one) | identical requests, same answer for everyone | Old or wrong-user answers |

Most people start at 6. It has the highest risk, and it's worth less once 1 to 5 are done. Read the matching part of [references/fixes.md](references/fixes.md) before you make a change: most of these fail without an error.

### 4. Prove every change that can alter answers

Look in `list_experiments` first: somebody may have tested this model already. If a dataset has both models as prompt columns, `get_dataset_prompt_stats` gives their cost, tokens and time without a new run.

1. **Rows:** real inputs from production, with the long and hard ones and every known failure, and a column for the segment (intent, language, length). 100 rows show a clear loss. To prove "at most 5 points worse" plan about 250, and for 3 points about 700 (when one row in ten changes its verdict). Replace names, emails and other personal data with made-up ones, show the column mapping, and say that production text goes into a shared dataset. After a yes, use `create_dataset`, `create_dataset_column` and `add_dataset_rows`.
2. **Evaluator:** a code check where one is possible, otherwise a judge that was compared with human labels (the `futureagi-evals` skill). Keep the judge model the same for all variants.
3. **Run:** `create_experiment` with the current setup and the candidate in **one** run. For a model test that means two `prompt_config` entries with the same `prompt_id` and `prompt_version` (a saved version, not a draft) and a different `model`. Never compare against old saved answers. It starts at once and spends credits, so ask first. Start with `sample: {"size": 20, "seed": 7}` and `limits: {"max_cost_usd": 5}`, read the outputs, then run all rows.
4. **Read:** `get_experiment_results`, or on an older server `GET /model-hub/experiments/v2/<experiment_id>/stats/`. Look at the failed rows first (`get_experiment` counts them and shows the first error). They are left out of the averages and of the token totals, so a model that breaks on hard rows looks both better and cheaper. Divide the tokens by the finished rows, then multiply by today's prices; there are no dollars in the result. A score of exactly 0 can mean that the evaluator has no result.
5. **Decide row by row** (`get_dataset` with the `snapshot_dataset_id` from `get_experiment`, or its `dataset_id` when that is empty): count the rows that only the current setup passes (lost) and only the candidate passes (won), and read every lost row. Accept if (lost − won + 1.64 × √(lost + won)) ÷ rows is at most the agreed margin. Lost minus won alone is not proof: it ignores luck. With fewer than 3 ÷ margin rows (60 rows for 5 points) don't accept at all, even when nothing was lost. A segment is too small for this test, so look for lost rows that pile up in one.
6. **If the small model loses**, give it one round of its own prompt work (clearer steps, two examples) and run again on fresh rows: the new prompt was fitted to the old ones. If it still loses, use it only for a segment where it passes the test in point 5 on enough rows of that segment alone.

A multi-step agent can't be tested as one prompt. Run the app itself over the rows, once per variant, and score the final answer. Or use a simulation (the `futureagi-simulate` skill).

### 5. Ship one change at a time and measure it live

The user decides on the release. Propose a small, random part of the traffic first, with the model and the change name on the spans, and compare both variants in the same window (the last point of the before/after queries). After a full switch, compare windows of the same length and the same weekdays:

- cost per trace, **and calls per trace**: a small model may need more turns or more retries
- tokens per call: a small model often writes longer answers
- cost per conversation, because users who got a poor answer ask again
- failed model calls, p95 time per trace and the online quality score
- answers that are cut off or empty (end of section 6)
- **cost per good answer** (query C): total cost ÷ answers that passed. This is the number to report

If the score drops below the margin, tell the user to undo the change, even when the bill went down.

### 6. Keep it down

Propose a hard budget on the gateway key, a budget per agent run, and a daily cost alert ([references/fixes.md](references/fixes.md)). A budget stops a loop on the day it starts; an alert only tells you about it. Ask for the amounts and who gets the alert, and get a yes before you create it.

## Report

Lead with the saving per month and what happened to quality. Then one table: change, cost per good answer before and after, quality before and after, p95 before and after, evidence (experiment, query window, trace links). State the source of the cost number, the windows, and what is measured and what is only estimated. End with the next fix in line and its expected saving.
