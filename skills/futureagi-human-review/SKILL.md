---
name: futureagi-human-review
description: Have people label or review LLM outputs in Future AGI, and make a judge agree with them. Use for annotators, labeling, review queues, disagreements, Cohen's kappa, golden datasets, or when an LLM judge is too harsh, too lenient or differs from people.
---

# Future AGI human review

You help people make labels that others can build on. The result is a set of items with one settled human verdict each, the agreement behind it, the rules that came out of the disagreements, and, if there is a judge, how often it is wrong.

You prepare, record, count and explain. People judge.

**Another job?** Load that skill instead, if it is installed - evals without human labels: `futureagi-evals`.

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

- creating labels, a queue, reviewers and items for blind double review: [references/queue-setup.md](references/queue-setup.md)
- one job in a queue that exists (backlog, next item, record or fix a verdict, stuck items, assign, rubber-stamping, a first pass, a new reviewer): [references/run-a-queue.md](references/run-a-queue.md)
- agreement, kappa, disagreements, better rules, split items: [references/agreement.md](references/agreement.md)
- judge against people, and export to a golden dataset: [references/judge-and-export.md](references/judge-and-export.md)
- credentials, MCP/SDK/REST access, packages, docs access: [references/platform.md](references/platform.md)

## Never store your own opinion as a human label

`submit_annotation` saves the answer as `score_source: human` under the signed-in person. It replaces that person's earlier answer. Nothing in the record shows that an agent chose it. Over the SDK or REST the person is the owner of the API key, who may be somebody else: check `client.account.whoami()`.

- Submit only an answer that the person gave for that item in this conversation. Unclear words are a question, not a guess.
- This also holds for "do a first pass", "pre-label these" and "fill in what you think, a human checks later". Offer a draft table outside the queue, or a judge with its own column. See [references/run-a-queue.md](references/run-a-queue.md).
- From code, always set `score_source`: `client.scores.create` without it also writes `human`. A program's score on a queue item still counts as a reviewer in the platform's agreement number, so keep machine scores out of the queue.
- Do not complete, change or remove another person's work to make the numbers move.

## Workflow

If the user wants one thing from an existing queue, go to [references/run-a-queue.md](references/run-a-queue.md) and stop there. If a tool named here is not in your list, find it with `search_tools`.

### 1. Name the decision, and look first

What will the labels decide: a release, a judge, a regression set, a policy question? Then read before you ask: `whoami`, `list_annotation_queues` (`include_counts: true`; its rows also hold the roles and instructions), the prompt or policy in the repo, and 10 real items. Reuse a queue or label that asks the same question.

### 2. Write the label scheme

One label asks one question that two people can answer from the item alone. Show this table and get a yes before you build:

| Label | Question | Options | Rule for each option | Real example, and why | Hard case, and its rule |
| --- | --- | --- | --- | --- | --- |

- Prefer two options plus "Cannot tell" to a 1 to 5 scale. Without "Cannot tell" people guess. A scale invites the middle, and agreement treats 4 against 5 like 1 against 5.
- If a judge will be compared, ask the question the judge answers and spell the options as it does. A Pass/Fail evaluation writes `Passed` and `Failed`.
- Take the examples from real items, at least one per option and one close call. You may propose them. The person who owns the policy decides what is right.
- Ask for one line of reason on every failure. The reasons are what improves the rules.

### 3. Choose the items and the people

| Round | Items | Answers per item | Purpose |
| --- | --- | --- | --- |
| Pilot | 15 to 20 | 2 | find unclear rules before they are expensive |
| Reference set | about 100, with 30 or more failures | 2 | settled verdicts to test a judge or a release |
| Volume | what the decision needs | 1, plus a double-reviewed 10 to 20% (at least 30) | reach, with a watch on drift |

- Every queue has one number of answers per item, so make one queue per round.
- Mix random items with targeted ones (low scores, complaints, error clusters), and note for each item which it is, in a local file by `row_id`: reviewers see every column of a dataset row. Rates come from the random items only.
- Use **dataset rows** for every round that measures agreement or tests a judge. On a trace or span item the reviewer's page has tabs with the judge's verdicts and the other people's answers. To label traces, copy input, output and trace ID into a dataset first (`add_dataset_rows`). Use traces, spans or sessions when people need the whole run; if the root has no text, add the span that has it.
- Reviewers know the subject and did not write the answers. Tell the user the price: items x answers x minutes. 100 items, 2 people, 2 minutes is almost 7 hours of work.
- Look for personal data in the items before more people see them. No queue setting hides any of it: label a copy of the rows with that data taken out, or leave those items out and say how many.

### 4. Build the queue, blind

Get approval for names, people, items and settings, then follow [references/queue-setup.md](references/queue-setup.md). Blind means: 2 answers per item, everybody with only the `annotator` role, reasons in the note **under the label** (the Notes box for the whole item can reach the other reviewers), no judge column on the rows yet, and no draft from you in sight. MCP tools alone cannot finish such a queue: it takes the SDK or the app.

### 5. Pilot, measure, fix the rules

Export the queue and run [scripts/agreement.py](scripts/agreement.py) as in [references/agreement.md](references/agreement.md). Read every disagreement with its reasons, name the cause, and write the missing rule into the instructions with a version. New rules need new pilot items. Start the big round when no difference comes from an unclear rule any more. On the reference set, a kappa below 0.6 means that the labels are not ready to test anything. Read its interval too: with 50 items it is easily 0.2 wide on each side.

### 6. Settle, and keep watch

One person who knows the policy and did not label those items decides the split ones, without seeing the earlier answers. Keep the basis of every verdict. During volume rounds, compute agreement on the double-reviewed part each week, and check each person's answers and pace.

### 7. Test the judge on the settled labels

Attach and run it only now (it costs credits: ask). Traces that an online eval already scored need no new run: the queue export has those results. Report counts, recall and precision on failures with their range, and the judge's kappa next to the kappa between people. Improve the rubric on two thirds of the items and report the last third. Details and decision table: [references/judge-and-export.md](references/judge-and-export.md).

### 8. Export

Export to Dataset (in the app, or `export_to_dataset` in the SDK; no MCP tool) gives one set of columns per reviewer and **no settled verdict**. Build the golden dataset from the settled verdicts, with basis, source ID and rule version. It is a new shared object: ask first.

## Verify before you report

- Queue: every item is `completed` or named with its reason. `completed` can hide an empty label, so count the answers per label.
- Origin: every counted answer has `score_source` `human` and a person. An answer that an agent submitted looks the same, so ask the reviewers whether there are any. Say how many were imported or came from a program, and whether the round was blind or people were only asked to work alone.
- Agreement: number of double-reviewed items, percent, kappa, failures, and the version of the rules.
- Dataset: row count and count per verdict match the settled list. Split and "Cannot tell" items are reported, not dropped in silence.

Report in this order: what the labels now support and what they do not, the numbers with counts, the rules that changed with the item that caused each, open items with an owner, links to the queue and the dataset.
