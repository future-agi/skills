---
name: futureagi-change-a-prompt
description: Edit, tune or debug a managed prompt and prove the new version is better before moving the Production label.
---

# Changing a prompt safely

Every prompt edit, however small, is a behavior change. Treat it like a code change: state a hypothesis, keep a baseline, run a test, then promote.

## 1. Start from evidence

Find out what's wrong before editing: the failing traces (filter by `prompt_template` attributes if they're linked), error clusters, or the user's examples. Write the hypothesis down: "The model ignores the 30-day refund rule when the customer is angry, because the rule is buried in paragraph 4."

## 2. Make the smallest edit that tests the hypothesis

- Fix one thing per version: move the rule up, make it explicit, or add one counter-example.
- Prefer concrete instructions and examples over adjectives ("Never offer refunds after 30 days. If asked, say X" beats "be careful about refunds").
- Keep output-format instructions stable. Downstream parsers depend on them.
- Check the variables: a renamed `{{variable}}` breaks every call site that compiles it.

Create the new version as a draft, commit it with a message that states the hypothesis, and **don't** move `Production`.

## 3. Compare against the baseline

Use a dataset that contains the failing cases plus a regression sample of normal traffic. Then run one of these:

- **An experiment**: the old version and the new version as two arms on the same dataset, the same model, and the same evals (`create_experiment`, see the `futureagi-evals` skill). This is the default.
- **Simulation**, for conversational agents: the same scenarios against both versions (the `futureagi-simulate` skill).
- **Workbench runs** for a quick look at a few inputs (`run_prompt`). That's not enough to promote on.

Promote only if the target failures improve **and** the regression sample doesn't get worse. Read the rows that flipped from pass to fail.

## 4. Let an optimizer search when hand edits stall

Prompt optimization runs over a dataset column and evals, using `random_search`, `bayesian`, `metaprompt`, `protegi`, `promptwizard` or `gepa`. It's covered in the `futureagi-agent-improvement` skill. Review what the optimizer produces like any other edit: check it for overfitting to the dataset and for dropped constraints.

## 5. Promote and watch

Move `Staging` first if the team uses it, then `Production`, with the user's explicit approval. After promoting:

- watch the online eval scores and error clusters filtered to the new version for a day
- keep the previous version's number handy, because rollback is a label move

Docs:

- Versions and labels: https://docs.futureagi.com/docs/prompt/concepts/versions-and-labels
- Commit and compare: https://docs.futureagi.com/docs/prompt/guides/commit-and-compare-versions
- Track performance: https://docs.futureagi.com/docs/prompt/guides/track-prompt-performance
