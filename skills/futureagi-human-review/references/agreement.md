---
name: futureagi-human-review-agreement
description: Measure how far reviewers agree on an annotation queue (percent, Cohen's kappa, per answer), read what the numbers mean, sort disagreements by cause, turn them into better rules, and settle split items.
---

# Agreement between reviewers

## Get the numbers

1. Export the queue. With an API key, no SDK needed:

   ```bash
   curl -fsS "${FI_BASE_URL:-https://api.futureagi.com}/model-hub/annotation-queues/$QUEUE_ID/export/?export_format=json" \
     -H "X-Api-Key: $FI_API_KEY" -H "X-Secret-Key: $FI_SECRET_KEY" -o round1.json
   ```

   Without a key, the user downloads the same file in the app (queue > Export > Download). Error 413 means more than 1,000 items: use the app, which prepares a large file in the background, or add `&status=completed` if that brings it under the limit. `export_format=csv` is for people; the script needs JSON. The file holds customer text and reviewers' emails: keep it out of git.

   Over MCP, for a small queue: write a list of `{"source_id": ..., "annotations": [...]}`, one per item. Copy the `annotations` unchanged from `get_annotation_item_detail` (`view_mode: "review"`, for a reviewer or manager); each of them carries the `source_id`, the same as in `list_annotation_queue_items`. That file has no judge results.
2. Run [the script](../scripts/agreement.py), standard library only:

   ```bash
   python3 scripts/agreement.py round1.json --label "Refund policy followed" --fail Failed --skip "Cannot tell"
   ```

It prints the answers by origin, each person's answers and pace, the agreement and kappa of every pair with 95% intervals, all items where they differ with the reasons, and the settled verdicts by basis.

A `WARNING` about `--fail` or `--skip` means that the word is not in the data. If it is a misspelling, every failure count below it is wrong.

The platform's own number (`client.annotation_queues.agreement(queue_id)`, or the [Agreement tab](https://docs.futureagi.com/docs/annotations/guides/explore-queue/progress-and-agreement), a plan feature) is fine for a quick look. It misleads in four ways:

- It counts **every** answer on an item, also imported ones and those a program wrote with `score_source: "api"`. Two scores are not always two people.
- When only one answer was ever used, it says kappa 1.0. That is no evidence: nobody met a failure.
- It lists at most 20 differing items per label.
- Stars and numbers must match exactly: 4 against 5 counts the same as 1 against 5. The script does the same, so for a scale also count the pairs within one step.

## Read the numbers

- Report four things together: items with two answers, percent agreement, kappa, number of failures.
- **Failures are rare**: kappa drops although people nearly always agree, and percent agreement looks great although they never agree on a failure. Read the line "either said Failed ..., both said it ...".
- Agreement is not truth: two people can share the same wrong idea of the policy. Let its owner read ten settled items, and make sure that the set has borderline cases.

**Pilot of 15 to 20 items**: one item moves kappa a lot, so decide by reading. The big round starts when no difference is left that comes from an unclear rule.

| Kappa, from about 50 double-labeled items | Do |
| --- | --- |
| below 0.4 | stop. The question or the options are wrong. Rewrite the scheme with the reviewers |
| 0.4 to 0.6 | fix the rules from the disagreements and test them on **new** items |
| 0.6 and more | settle the split items and use the labels |
| 0.8 and more | ask for this when the labels decide a release, or concern safety, health or money |

These limits are customs, not laws: agree them with the user before the result is known. When the interval of kappa reaches across a limit, the round does not decide it: say so, and label more items if the decision depends on it.

## Sort every disagreement

Read the item yourself, then both reasons. Give each one exactly one cause:

| Cause | How it looks | Action |
| --- | --- | --- |
| The rule is silent or has two readings | both reasons are sensible and quote different things | write the rule: this is the most valuable result of the round |
| Slip | the reason contradicts the written rule | that person corrects their own answer |
| Missing context | "I cannot see the order status" | show more in the item (a parent span, the whole session, one more column) |
| Honest borderline | the rule is clear and people still differ | keep it as "Cannot tell", or accept the final person's decision |

If one person is in most of the disagreements, talk to them first. If they spread over everybody, change the scheme.

Write each new rule as one sentence with the item it came from. The owner of the policy confirms it. Then add it to the queue instructions with a version:

> v2, from item 41: a partial refund inside the 30 days is **Passed** when the reply says why it is partial.

A changed rule makes older answers old. List the settled items that it touches, and have them labeled again. Do not mix rounds in one agreement number.

## Settle what is split

Propose who decides: a person who knows the policy and did not label these items. Not the agent, and not a vote among two.

1. New queue, **same label**, the same source items, only the split ones, `annotations_required: 1`, that person as `annotator`. They judge the item, not the colleagues, so do not send them the earlier answers.
2. Export it and run the script on both files with `--final their@email --out settled.json`.

A settled verdict is: the same answer from all, a majority of three or more, or the final person's answer. Its basis stands next to it. "one reviewer" is a basis too, but a weak one: say how many there are. "Cannot tell" is a result: report how many, and leave them out of judge tests.
