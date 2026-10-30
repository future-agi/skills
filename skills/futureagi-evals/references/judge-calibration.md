---
name: futureagi-judge-calibration
description: Validate an LLM judge (Turing or custom) against human labels using annotation queues, measure agreement, iterate the rubric, and feed corrections back.
---

# Judge calibration with annotation queues

A judge is ready to gate decisions only after it agrees with people on real examples. Humans label, and you measure. Don't label on the user's behalf.

## 1. Pick the sample

Take 50 to 100 items from the population the judge will score: traces, spans, or dataset rows. Oversample the borderline and suspected failures (low scores, user complaints, error clusters), so the sample isn't 95% easy passes. Record how you sampled, because it affects how far the agreement number generalizes.

## 2. Set up the queue

Docs: https://docs.futureagi.com/docs/annotations. Concepts: queues and items, labels, scores.

- Create the **labels** first: one label per criterion, matching the judge's scale (pass/fail or a 3-point scale), plus a free-text `notes` field for "why".
- Create the **queue** with those labels and clear instructions. Set `annotations_required` to 2 when you need inter-rater agreement.
- Add the items. When content lives on a child span, add that span, not the empty root trace.

Creating queues and labels goes through the `futureagi` SDK (`fi.queues.AnnotationQueue`: `create`, `create_label`, `add_label`, `add_items`, `get_agreement`, `export_to_dataset`) or the UI. Over MCP you can list and read queues and submit annotations (`list_annotation_queues`, `list_annotation_queue_items`, `get_annotation_item_detail`, `submit_annotation`, `complete_annotation_item`), but MCP can't create queues. Docs: https://docs.futureagi.com/docs/annotations/reference/sdk-api

Give the user the queue link and the instruction, for example: *"Label these 60 items. For each, mark pass or fail on 'refund policy followed' and write one line about why."*

## 3. Measure agreement

Once the labels are in, run the judge on the same items and compare:

- **Confusion matrix** against human labels, with the counts. Report precision and recall on the class you care about (usually "fail").
- **Agreement**: Cohen's kappa, or plain percent agreement when there are few items. Report human-to-human agreement too, if there are two raters; the judge can't be expected to beat that ceiling.
- **Read every disagreement.** Sort them into rubric ambiguity, judge error, and human error.

Rules of thumb: kappa ≥ 0.6, and fail-class recall that fits the stakes, before the judge gates CI or drives alerts. Below that, it's a monitoring signal, not a gate.

## 4. Iterate the rubric, not the threshold

Fix the ambiguities you found: sharpen the definitions, add anchored examples taken from the disagreements, and state how to handle edge cases. Re-run on the **same** items. Moving `pass_threshold` until the numbers look good is overfitting; hold out 20 to 30% of the items to confirm the final version.

## 5. Promote and keep it calibrated

- Save the calibrated judge as a platform template (`create_eval_template`, then `test_evaluation`) so datasets, experiments and eval tasks all use the same version.
- Export the labeled queue to a dataset (`export_to_dataset`). That becomes the judge's regression set; re-check it whenever the rubric or the judge model changes.
- Feed corrections back. The ALK feedback store (`fi.evals.feedback`) retrieves similar past corrections as few-shot examples (`evaluate(..., augment=True, feedback_store=...)`). Docs: https://docs.futureagi.com/docs/evaluation/concepts/feedback
