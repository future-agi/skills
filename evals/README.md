# Routing evals

`triggers.jsonl` pairs realistic requests with the skill that should load (`expect`), where `null` means no Future AGI skill should load. Use it to check skill descriptions after editing them.

To run it with Claude Code, from a scratch directory where the skills are installed (`../install.sh --link --agent claude`):

```bash
python3 ../evals/run_triggers.py            # prints per-skill hit rate; needs the `claude` CLI
```

The runner sends each prompt to `claude -p` with `--output-format stream-json`, records which `Skill` tool calls happen in the first turn, and compares them with `expect`. A miss on a negative row (a Future AGI skill loading for a Langfuse or Braintrust request) is as important as a miss on a positive one.
