---
name: futureagi-protect
description: Add runtime guardrails - choose gateway guardrail rules or the Protect SDK, call Protect correctly, and avoid its known sharp edges.
---

# Guardrails: gateway rules or Protect

These are two separate surfaces, and `protect()` doesn't read the dashboard's guardrail configuration.

- **Traffic goes through the gateway**: use gateway guardrail rules (Gateway → Guardrails → Rules). They apply to every request without code changes. Pre-stage rules block before the model runs; post-stage rules check output but can't stop a stream that has already been sent. Docs: https://docs.futureagi.com/docs/command-center/features/guardrails
- **No gateway**, or you need a check at a specific point in the code (a tool argument, retrieved text, a final answer): use the Protect SDK. Docs: https://docs.futureagi.com/docs/protect

## Protect SDK

It ships in `agent-learning-kit`: `from fi.evals import Protect`. The import gives you `None` when optional dependencies are missing, so check for that.

```python
from fi.evals import Protect

guard = Protect()  # reads FI_API_KEY / FI_SECRET_KEY from the environment
result = guard.protect(
    inputs=user_message,
    protect_rules=[{"metric": "prompt_injection"}, {"metric": "toxicity"}],
    action="Sorry, I can't help with that request.",
    reason=True,
    timeout=30000,  # milliseconds
)
if result["status"] == "failed":
    return result["messages"]  # the action text
```

Signature: `protect(inputs: str | list[str], protect_rules: list[dict], action=..., reason=False, timeout=30000, use_flash=False)`.

- **Allowed `metric` values**: `toxicity`, `bias_detection`, `prompt_injection` and `data_privacy_compliance` (PII). `content_moderation` and `security` are deprecated but still accepted. Anything else raises an error, including `bias`, `sexist` and `pii`, which one docs page lists.
- **Rule keys**: `metric` (required) and an optional per-rule `action`. Putting `contains`, `type` or `reason` inside a rule raises `SDKException`.
- **Result**: `status` (`passed` or `failed`), `failed_rule` (always a **list**, empty when the input passes), `messages` (the action text, or the input when it passes), `reasons`, `completed_rules`, `uncompleted_rules` and `time_taken` (seconds).
- **Keys must be in the environment.** Passing `fi_api_key=` and `fi_secret_key=` to `Protect()` doesn't help: it fails without the env vars, and when they're set the env vars win.
- **Use Protect with platform keys** (`FI_*`), not gateway keys.
- **Know the install cost.** `agent-learning-kit` is a heavy runtime dependency (LiteLLM, agent SDKs, OpenTelemetry), and it can't share an environment with `futureagi`. If the app already fetches prompts with `futureagi`, prefer gateway guardrails over adding Protect to the app process.

## Sharp edges

- With `use_flash=True` and a single string input, a pass returns `inputs[0]`, which is the string's first character. Pass a list, or ignore `messages` when the status is `passed`.
- `timeout` doesn't strictly bound wall-clock time, because worker threads finish before the call returns. Put your own deadline around it on latency-critical paths.
- Every call is a network round trip. Decide whether the app should **fail open** (allow the input) or **fail closed** (block it) when Protect errors or times out, and make that choice explicit in the code and in your summary.

## Rollout

1. Pick the checks from the threat: `prompt_injection` on user input and on retrieved or tool text that reaches the model; `data_privacy_compliance` on output that leaves the system; `toxicity` and `bias_detection` on user-facing output.
2. Run in log-only mode first. That's `X-Guardrail-Policy: log-only` on the gateway, or record Protect results without blocking. Review what would have been blocked: https://docs.futureagi.com/docs/protect/guides/review-guardrail-activity
3. Measure false positives on real traffic before you enforce. A guardrail that blocks legitimate users is an outage.
4. Track guardrail hits as a metric: gateway logs or the `x-agentcc-guardrail-triggered` header, or traced Protect calls.

Check reference: https://docs.futureagi.com/docs/protect/reference/guardrail-checks
