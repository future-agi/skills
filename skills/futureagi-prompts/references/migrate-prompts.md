---
name: futureagi-migrate-prompts
description: Move hardcoded prompts from a codebase into Future AGI templates and switch the code to fetch them by label, without changing behavior.
---

# Migrating prompts into Future AGI

The goal is the same model input as before, served from Future AGI. Behavior must not change in the migration commit. Improvements come later, as separate versions.

## 1. Inventory

Find every prompt: system prompts, f-strings or template literals passed to model calls, prompt files (`.txt`, `.md`, `.jinja`, YAML), and framework prompt objects (LangChain `ChatPromptTemplate`, LlamaIndex templates, DSPy signatures). For each one, record:

- the file and line, and which model call consumes it
- the variables it interpolates and where they come from
- whether it has conversation history (a placeholder candidate)
- the model and parameters at the call site

Present the inventory as a table and agree on which prompts move. Skip trivial one-liners and prompts generated from data, where a template adds nothing.

## 2. Convert faithfully

- Turn interpolations into `{{name}}` variables. Keep the exact text, whitespace and message order, and preserve the role split (system, user, assistant).
- History or multi-message slots become a placeholder entry (`{"type": "placeholder", "name": "history"}`).
- Logic around a prompt (conditionals that add sections) has two options. Keep the logic in code and pass the result in as a variable, or split it into separate templates. Never hide behavior changes inside the template.
- Name templates after their job (`support-agent-system`, `ticket-classifier`), not after files.
- Put the call site's model and parameters in `model_configuration`, so the template is runnable in the Workbench.

## 3. Create and label (with approval)

For each template, using the SDK (`fi.prompt`), the Prompt Workbench, or the REST API. Over MCP, `create_prompt_with_text` with `is_draft` false saves the messages and model settings as v1 in one call. MCP can't move labels or write a commit message, so set the label with the SDK or the Workbench.

1. Create it with its messages and `model_configuration`.
2. Commit v1 with the message "Migrated from <file>".
3. Set the `Production` label to v1.

Show the user the list of templates you'll create before you write anything.

## 4. Switch the code

At each call site, replace the inline prompt with `Prompt.get_template_by_name(name, label=...)`, then `.compile(**variables)`, and pass the result to the existing call. Keep the call site's model and parameters as they are unless the user wants the template to drive them.

- Fetch at the request path. The SDK caches for about 5 minutes per (name, label), so it doesn't hit the API on every request.
- Make the label configurable (`PROMPT_LABEL`, defaulting to `Production`) so staging can test new versions.
- Decide the fallback (bundled default text or fail fast) and say which you chose.
- Up to `agent-learning-kit` 0.3.8, it and `futureagi` overwrite each other's files; keep them apart. If the app also runs evals in-process, move the evals to a separate job or use MCP.

## 5. Prove nothing changed

For each migrated prompt, compile it with representative variables and diff the result against the old inline prompt's rendered messages. They should be identical, apart from whitespace you deliberately normalized. Run the app's existing tests. If tracing is on, add `using_attributes(prompt_template=..., prompt_template_label=...)` so traces show which version served each request.

## 6. Report

List the templates created (with links), the call sites changed, the fallback behavior, and how to roll back (move the label back to the previous version).
