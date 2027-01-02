---
name: futureagi-reduce-cost-fixes
description: How to do each cost or latency fix and check that it works - retries and loops, provider prompt caching, batch, shorter prompts and answers, faster answers, cheap-first routing, response and semantic cache, fallbacks, budgets and cost alerts.
---

# Fixes

Gateway facts were read in its source, release 1.68.3 (December 2026), not tried on a running gateway. No MCP tool changes gateway settings: read them with `get_gateway_config` (`id` is `default`), and let the user change them in the app. Provider prices and limits change often, so open the linked page and never quote a price from memory.

## Retries, loops and duplicate calls

- **Retries multiply.** The OpenAI and Anthropic SDKs retry twice by default. The gateway can retry a routed call too, and then goes through the fallback chain. A retry wrapper in the app comes on top. Keep one layer: with the gateway in front, set `max_retries=0` on the SDK client and remove the wrapper.
- **Traces hide SDK retries.** Three HTTP calls inside one SDK call give one span with status OK. In `list_gateway_request_logs`, each SDK retry is its own row, and `attempt_count` counts the gateway's own attempts.
- **A timeout is the expensive retry.** The provider can finish and bill an answer that nobody reads, and the failed span shows no tokens and $0. Raise the timeout or stream before you add retries.
- **Loops:** stop when the agent makes the same tool call with the same arguments again. An empty tool result with no reason is a common cause, so return "no result, don't retry" as text.

## Provider prompt caching

1. **Order the prompt from fixed to changing.** One changed character makes everything after it uncached. Usual culprits: a date or time in the system prompt, a user name at the top, a request ID, tools or JSON keys in a different order, retrieved chunks before the instructions.
2. **Check the minimum length** for the exact model. It is between 512 and 4,096 tokens, and below it nothing is cached and no error appears. A smaller model can have the higher minimum, so a model switch can lose the cache discount.
3. **Switch it on where needed.** OpenAI and Gemini cache by themselves. Anthropic needs `cache_control` in the request.
4. **Count the write price.** Anthropic, OpenAI from GPT-5.6 on, and Gemini 4 (from 12 January 2027) charge 1.25 times the input price to store a prefix for the default 5 to 30 minutes, and a tenth or less to read it. One reuse in that time already pays; a longer lifetime costs 2 to 2.5 times and needs two. A prefix that is used once costs more with caching than without. These OpenAI and Gemini models store it unasked, so switch writes off for one-off prompts (the provider pages show how).
5. **Prove it** with `cached_input_share` (query 2), or, if that is null, with the usage block of two equal requests sent one after the other (two paid calls, so ask): `prompt_tokens_details.cached_tokens` (OpenAI chat; `input_tokens_details.cached_tokens` in the Responses API) or `cache_read_input_tokens` (Anthropic).

**Don't look for this saving in the trace cost.** Where the platform sets the price, it charges every input token at the full rate. Real cost = trace cost − cached tokens × (input price − cached price) + written tokens × (write price − input price). Query 2 doesn't return the written tokens: log them from the usage block (`cache_creation_input_tokens` at Anthropic, `cache_write_tokens` at OpenAI), or the result is too low. Leave out spans that brought their own cost (`calls_with_own_cost`). On model spans that you create yourself, send the real cost as `gen_ai.cost.total`, and every trace, dashboard and alert is right from then on: https://docs.futureagi.com/docs/observe/concepts/token-and-cost. (That page says Anthropic's cached tokens are missing from the input. With traceAI-anthropic 0.1.14 and 0.1.15 they are included, so the cost reads high, not low.) The gateway's own request cost does count cached tokens.

Load balancing over several providers or accounts splits the cache, because each one has its own.

Provider pages: https://developers.openai.com/api/docs/guides/prompt-caching, https://platform.claude.com/docs/en/build-with-claude/prompt-caching, https://ai.google.dev/gemini-api/docs/caching.

## Send less, write less, or wait longer

- **Batch:** OpenAI, Anthropic and Gemini charge about half for answers within 24 hours. Same model, same answers.
- **Send less:** cut old tool results first; they are the biggest and the least useful. Lower the number of retrieved chunks step by step and watch a groundedness score. Changing the history or the tool list in the middle of a conversation also breaks the prompt cache, so count both effects.
- **Write less:** ask for the exact shape ("one sentence", "only the JSON"). `max_tokens` is a safety limit, not a way to shorten: it cuts the answer in the middle. After lowering it, count the answers that were cut off (end of section 6 in the spend queries).
- **Reasoning** is billed as output. Where `reasoning_output_share` is high, try a lower reasoning effort before you try another model.

## Answer faster

- **Run independent work at the same time:** tool calls, retrievals, checks. It costs nothing and changes no answer.
- **Stream** when a person reads the answer. The total time stays the same, so judge it by time to first token: `time_to_first_token` in `query_dashboard_metrics`. It is empty until something records it. traceAI-openai doesn't (up to 0.1.17), so measure it in the app and set `gen_ai.server.time_to_first_token` on the span.
- **Shorten the output** before the input: the time of a model call grows mostly with the tokens that it writes. A cached prefix mainly shortens the wait for the first token.
- A bad p95 with a normal p50 is usually one slow tool, a retry or a loop, not the model. Give that tool a timeout.

## Smaller model for some of the traffic

- **Best: set the model per step in code.** Classification, routing, extraction and rewriting are the first candidates; the final answer is the last.
- **Cheap first, then the big model** when a check in your code fails (invalid JSON, missing field, "I don't know"). It costs small + p × big, where p is the share that goes on to the big model, so it saves only while p < 1 − small ÷ big. It also adds a full call of waiting time for that share.
- **A gateway fallback is not that.** It fires on an error or a timeout, never on a bad answer.
- **Complexity routing in the gateway** scores length, number of messages, tools and keywords. It can't see difficulty, so a short hard question goes to the small model. Use it only when you can't change the app, and prove it like any other model change: https://docs.futureagi.com/docs/command-center/features/routing
- Check which model really ran: `resolved_model` in `list_gateway_request_logs`, or `model` on the span.

## Response cache

It saves the whole call, but only when the same request comes again: FAQ buttons, retries of the same job, test runs. Measure repeats first (the last query of section 5).

- **On the hosted gateway (`gateway.futureagi.com`) it is off, and the organization's cache switch doesn't turn it on** (release 1.68.3; the docs don't say so). The answers then have no `x-agentcc-cache` header. Cache in the app instead, by intent plus everything that changes the answer, and never plan a saving from the hosted gateway.
- **Self-hosted: two switches**, `cache.enabled` in the gateway's config file and the organization's cache setting. Entries live 5 minutes by default. Only answers without streaming are cached. Streams, embeddings, the Responses API, and calls that go to Claude or Gemini in their own format never are.
- An exact hit needs the same messages, model and settings. A timestamp in the prompt means no hit, ever.
- **It can give one user another user's answer.** The `user` field and the metadata are not part of the key. If the answer depends on something outside the messages (the signed-in user, live stock, today's date), send `x-agentcc-cache-namespace: <user or tenant>`, or skip the cache with `Cache-Control: no-store`.
- **The "semantic" cache doesn't match by meaning**, although the docs say so. Up to 1.68.3 it compares groups of letters. The docs' own example ("What's the weather today?" and "Tell me today's weather") scores 0.54 and misses. "How do I turn **on** two-factor login for my account?" and the same with **off** score 0.93, which is a hit at the documented limit of 0.85: the wrong answer. Later versions match only the same words in the same order. Don't use it for questions from people.
- **For the same question in other words**, find the intent in the app and send it as the cache key: `x-agentcc-cache-key: refund-policy:en:v3` (not in the docs). The gateway then compares only this key, not the messages and not the model, so put everything that changes the answer into it, and send no key when the intent is unsure.
- Verify: send one request twice and read the response header `x-agentcc-cache` (`miss`, then `hit_exact`; `skip_org_disabled` means the organization's switch is off). Then read the hit rate in `get_gateway_analytics`.

## Fallbacks

A fallback protects uptime and can raise the bill. List `fallback_used: true` requests with `list_gateway_request_logs`, and compare their cost with the primary. Put a model of the same price class first in the chain, test it with the same evaluation, and fix the cause (rate limit, timeout) when fallbacks are more than a few percent.

## Budgets and alerts

- **Budget** in Gateway > Budgets: per key, team, user, tag or model, with a hard limit. A used-up budget answers HTTP 429 with `org_budget_exceeded` or `budget_exceeded`, which SDKs retry by default: handle the code and stop. It covers only traffic that goes through the gateway. No MCP tool sets it. https://docs.futureagi.com/docs/command-center/features/rate-limiting
- **Never send only the `budgets` section to `POST /agentcc/org-configs/`.** The call saves a whole new configuration, and every section that you leave out (guardrails, routing, rate limits) is reset. Use the app.
- **Per agent run:** send `x-agentcc-run-id` and `x-agentcc-budget-usd: 0.50` with every call of the run. Without a run ID the budget covers only that one call.
  - Each call is checked at its **worst case**: all input plus the full `max_tokens`. When the rest of the budget can't cover that, the gateway first **lowers `max_tokens`** (not below 256) and says so only in the header `x-agentcc-max-tokens-clamped`. So the last answers of a run can be cut off without an error. Log that header, and set a realistic `max_tokens`.
  - After that, HTTP 402 `agent_budget_exhausted`, which SDKs don't retry. A model without a price is refused.
- **Daily cost alert** on the Observe project: metric Daily cost (USD), `daily_cost`. Create it with `create_alert_rule` if the server has it (`threshold_type: "static"`; the default compares with the past average, in percent), otherwise in the app: https://docs.futureagi.com/docs/observe/guides/setup-alerts. It adds up trace cost, so it reads high when prompt caching works or an agent span repeats its calls.
- Spend on evaluations is separate: `get_usage_overview` shows it (disabled or missing: the Usage page in the app, or `GET /usage/v2/usage-overview/?period=YYYY-MM`). Lower `sampling_rate`, or use a code check in place of a judge, before you change the app.
