---
name: futureagi-judge-calibration
description: Validate an LLM judge (Turing or custom) against human labels - sample, blind labels, agreement, rubric fixes, and feeding corrections back.
---

# Judge calibration

A judge can gate decisions only after it agrees with people on real examples. People label, you measure: never submit your own opinion as a human label. For the full job (label scheme, blind queue, disagreements, golden dataset) use the `futureagi-human-review` skill. If it isn't installed, this page is enough to check one judge.

## 1. Sample

Take about 100 items from what the judge will score, with 30 or more failures. Mix random items with suspected failures (low scores, complaints, error clusters) and note which is which: only the random part says how often something happens.

## 2. Get the labels

- One label per criterion. Ask the judge's own question with the judge's own words (`Passed`, `Failed`), plus "Cannot tell", and one line of reason for every failure.
- Put the items in a dataset and label the **dataset rows**. On a trace or span, the reviewer's page also shows the judge's verdict. For the same reason, run the judge on the dataset only after the labels are in.
- Two people per item, at least on a part of them. Without that you don't know how far people agree with each other.
- Build the queue in the app (https://docs.futureagi.com/docs/annotations/guides/create-queue) or with `fi.platform.Client` from `futureagi`: `annotations.labels.create`, `annotation_queues.create` (`annotations_required=2`, `auto_assign=True`, `annotator_ids`), `annotation_queues.items.add`, then `annotation_queues.update_status(id, status="active")`. Don't use the older `fi.queues.AnnotationQueue`: it can't set reviewers. Ask before you create anything.
- Read the answers back with `annotation_queues.export(id)`.

## 3. Measure

- Count the four cases, judge against people. Report recall and precision on **failures**, with counts: 9 of 10 caught can mean anything from 60% to 98%.
- Report Cohen's kappa next to the kappa between the two people. The judge can't be expected to beat that.
- `compute_confusion_metrics(tp, fp, tn, fn)` in `fi.evals.feedback` counts a pass as positive. Recall on failures is its `catch_rate`, not its `recall`.
- Read every disagreement and sort it: unclear rubric, judge error, or human error.

Below a kappa of 0.6 the judge isn't ready for a trend, an alert or a gate. A gate or an alert also needs the user's own limit for missed failures and false alarms, met on held-out items.

## 4. Fix the rubric, not the threshold

Keep a third of the items aside. On the rest, add the missing rules and take examples from the disagreements, then run the judge again. Moving `pass_threshold` until the numbers look good is overfitting. Report the result on the held-out third, once.

## 5. Keep it calibrated

- Save the judge as a platform template (`create_eval_template`, then try the saved one with `run_evaluation`, or with `test_evaluation` and its `template_id` on a server without that tool), so datasets, experiments and eval tasks use the same version.
- Keep the labeled items as the judge's regression set, and run them again when the rubric or the judge model changes. `annotation_queues.export_to_dataset` writes one set of columns per reviewer and no settled verdict, so add that column yourself.
- The ALK feedback store (`fi.evals.feedback`) can give past corrections to the judge as examples: `evaluate(..., augment=True, feedback_store=...)`. Don't test on items that are in the store. Docs: https://docs.futureagi.com/docs/evaluation/concepts/feedback
