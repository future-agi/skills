---
name: futureagi-prompts
description: Manage prompts in Future AGI - move them out of the code, version, label, release, roll back, fetch at runtime. Use for prompt versions, production or staging labels, editing or tuning one prompt, fi.prompt, get_template_by_name or the Prompt Workbench.
---

# Future AGI prompt management

Prompts in Future AGI are named **templates** with **versions** (draft, then committed) and **labels** (for example `Production` and `Staging`) that point at a version. Apps fetch a template by name and label at runtime, so promoting or rolling back a prompt is a label move, not a deploy.

**Another job?** Load that skill instead, if it is installed - comparing prompt versions on a dataset: `futureagi-evals`; publishing agent skills: `futureagi-skills-registry`.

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

- moving hardcoded prompts from a codebase into Future AGI and switching the code to fetch them: [references/migrate-prompts.md](references/migrate-prompts.md)
- editing, tuning or debugging a prompt, and proving the change is better: [references/change-a-prompt.md](references/change-a-prompt.md)
- credentials, MCP/SDK/REST access, packages, docs access: [references/platform.md](references/platform.md)

## SDK essentials

Python: `pip install futureagi`, then `from fi.prompt import Prompt` (the `futureagi` package installs the `fi` namespace). TypeScript: `npm install @future-agi/sdk`. The full call reference is at https://docs.futureagi.com/docs/prompt/reference/sdk-api.

```python
from fi.prompt import Prompt

prompt = Prompt.get_template_by_name("support-agent", label="Production")   # cached about 5 min, falls back to stale on fetch errors
messages = prompt.compile(company_name="Acme", customer_question=question,
                          history=chat_history)                             # placeholder takes a message list
```

- Resolution order: an explicit `version` (format `"v3"`), then an explicit `label`, then whatever `Production` points at, then the template's default version.
- `compile()` substitutes each `{{name}}` and expands placeholder entries into message lists. Then pass `messages` to the existing model call. The template's `model_configuration` holds model name and parameters, so decide with the user whether the app should honor it or keep its own.
- TypeScript differs: `Prompt.getTemplateByName()` returns a raw `PromptTemplate`, which you wrap in `new Prompt(tpl)` before calling `.compile()`.
- Lifecycle: `create()` makes draft v1, `save_current_draft()` saves it, `commit_current_version(message=..., set_default=..., label=...)` commits, and `create_new_version(...)` opens the next draft. Labels: `assign_label`, `remove_label`, `set_default_version`. `create()` on an existing name raises `TemplateAlreadyExists`.
- The SDKs no longer run prompts. Run and compare versions in the Prompt Workbench, through MCP `run_prompt`/`get_prompt_run`, or as dataset experiments.

## Link prompt versions to traces

Wrap the model call so its spans carry the template identity. You can then filter traces and compare quality by prompt version:

```python
from fi_instrumentation import using_attributes
with using_attributes(prompt_template="support-agent", prompt_template_label="Production",
                      prompt_template_version=prompt_version, prompt_template_variables=variables):
    response = client.chat.completions.create(model=model, messages=messages)
```

`using_attributes` comes from `fi-instrumentation-otel`; see the `futureagi-tracing` skill. Docs: https://docs.futureagi.com/docs/sdk/tracing/log-prompt-templates

## MCP tools

Read each schema before calling it.

- Read: `list_prompt_templates`, `get_prompt_template`, `list_prompt_versions`, `get_prompt_run`, `list_prompt_labels`.
- New prompt with its text: `create_prompt_with_text`. `create_prompt_template` makes an empty one.
- New text for an existing prompt: `run_prompt` with `is_run` false saves it without a model call. With `is_run` "prompt" it runs the version and costs credits.
- Name, description or folder: `update_prompt_template`.
- Default version: `set_default_prompt_version`. Apps that load the prompt by name, without a version or label, can get it at once (the SDK tries the `Production` label first), so ask the user before you change it.
- `delete_prompt_template` deletes for good. Ask first.

No MCP tool moves a label: use the SDK or the Workbench, get approval, and say which label moves. If the server lacks one of these tools, use the SDK or the Workbench for that step too.

## Rules

- **Labels are a deployment.** Moving `Production` changes live behavior in every app that fetches it. Commit a new version, test it under `Staging` or a pinned version, and move `Production` only with the user's explicit go-ahead.
- **Pin versions in experiments and CI** (`version="v7"`) so results are reproducible. Fetch by label in the app.
- **Keep a code fallback** for prompt-critical paths. The SDK serves stale cache on fetch errors, but a cold start with the API down has nothing cached. Decide with the user whether to ship a bundled default.
- **One prompt, one owner.** Don't create near-duplicate templates per environment; use labels.
