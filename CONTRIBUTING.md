# Contributing

Thanks for improving the Future AGI skills. The bar is simple: an agent with the skill should do the job better than an agent reading the docs. Read [AGENTS.md](AGENTS.md) first.

## Workflow

1. Open an issue (or comment on one) describing the gap: what the agent did, what it should have done, and the package versions involved.
2. Make the change on a branch:
   - Skill text: `skills/<name>/SKILL.md` or `skills/<name>/references/*.md`.
   - Shared rules or platform facts: edit `shared/`, then run `python3 scripts/sync_shared.py`.
   - New or changed code snippet: add or update the matching test in `tests/`.
3. Check locally:

   ```bash
   python3 scripts/validate.py            # format, links, budgets, manifests, sync
   python3 scripts/validate.py --online   # also checks docs URLs against the live llms.txt
   ./tests/run.sh                         # smoke tests in clean virtualenvs (needs uv)
   ```

4. If skill behavior changed, bump the version in all plugin manifests (see AGENTS.md) and add a `CHANGELOG.md` entry.
5. Open the PR with the evidence: the command you ran, the version you checked against, or the trace or result that proves the new guidance.

## Adding a skill

Add one only when the task is a distinct workflow that users ask for in its own words, and that wouldn't fit as a reference in an existing skill. A new skill needs:

- `skills/<name>/SKILL.md` with the ground-rules markers (copy them from any existing skill) and a `## Use case specific references` list.
- A row in the README skills table and in the routing table of the `futureagi` hub skill.
- Trigger examples in `evals/triggers.jsonl`.
- Its capabilities in `capabilities.json`, then `python3 scripts/capabilities.py`. A new reference in an existing skill needs this step too.

## Testing a skill with an agent

Install from your checkout with `./install.sh --link --agent claude` in a scratch project, then try the prompts from `evals/triggers.jsonl` for the skill you changed. Check that the right skill loads, and that the agent follows the workflow through to verification.
