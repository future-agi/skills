---
name: futureagi-human-review-queue-setup
description: Create the labels, the annotation queue, its reviewers and its items so that two people can label the same item without seeing each other's answer - over MCP, the futureagi SDK or the app.
---

# Set up a blind double-review queue

## Which way in

1. **SDK**, the only way that does everything (`pip install futureagi`, its own environment). Use `fi.platform.Client`, shown below. Do not use the older `fi.queues.AnnotationQueue` (0.9.0): it cannot set reviewers or `auto_assign`, its `assign_items` sends a field the API refuses, and its `get_agreement().per_label` is always empty.
2. **App.** Annotations > Labels, then Queues > Create Queue. Give the user the settings from the table below. Guides: https://docs.futureagi.com/docs/annotations/guides/create-label and https://docs.futureagi.com/docs/annotations/guides/create-queue
3. **MCP** prepares a queue but cannot finish it. Newer servers have `list_annotation_labels`, `create_annotation_queue` and `add_annotation_queue_items` (read their schemas). If `create_annotation_queue` has no `auto_assign`, the reviewers get "This item must be assigned before it can be annotated", and the queue stays a draft. A person then finishes it in the queue's settings in the app: turn on **Auto-assign items to all annotators**, set the creator's role to manager only, activate. No MCP tool creates labels.

Reuse a label that asks the same question: agreement and comparisons go by label.

## Create it (after the user approved the plan)

The people must already be members of the workspace; `StopIteration` means that nobody has that email. You fill in `REVIEWER_EMAILS`, `ROW_IDS` (`row_id` in `get_dataset`) and `GUIDE`.

```python
from fi.platform import Client

client = Client()  # reads FI_API_KEY and FI_SECRET_KEY
me = client.account.whoami()
people = f"/model-hub/organizations/{me.organization.id}/users/"

def user_id(email):
    found = client.request("GET", people, query={"search": email}, unwrap=None)
    return next(u["id"] for u in found["results"] if u["email"].lower() == email.lower())

REVIEWERS = [user_id(email) for email in REVIEWER_EMAILS]

label = client.annotations.labels.create(
    name="Refund policy followed",
    type="categorical",
    description="Does the reply follow the refund policy? See the queue instructions.",
    allow_notes=True,  # off by default, and then every reason is dropped without an error
    settings={
        "options": [{"label": "Passed"}, {"label": "Failed"}, {"label": "Cannot tell"}],
        "multi_choice": False, "rule_prompt": "", "auto_annotate": False, "strategy": None,
    },
)
queue = client.annotation_queues.create(
    name="Refund policy, round 1",
    label_ids=[label.id],
    instructions=GUIDE,  # the label scheme, in Markdown
    annotations_required=2,
    auto_assign=True,    # everybody may open every item
    annotator_ids=REVIEWERS,
)
# The creator joined with all three roles. The queue needs a manager, also when that person rates too.
roles = {person: ["annotator"] for person in REVIEWERS}
roles[me.id] = ["manager", "annotator"] if me.id in REVIEWERS else ["manager"]
client.annotation_queues.update(queue.id, annotator_ids=list(roles), annotator_roles=roles)
added = client.annotation_queues.items.add(
    queue.id, items=[{"source_type": "dataset_row", "source_id": row_id} for row_id in ROW_IDS],
)
# futureagi 0.9.0 returns a plain dict, not a model, as soon as one item is refused
added = added if isinstance(added, dict) else added.model_dump()
print(added["added"], "added,", added["duplicates"], "duplicates, errors:", added["errors"])
client.annotation_queues.update_status(queue.id, status="active")  # a draft queue refuses every answer
```

`source_type` is `dataset_row`, `trace`, `observation_span`, `trace_session`, `call_execution` or `prototype_run`. One call takes up to 1,000 items. For traces, spans and sessions also pass `project_id`. A trace whose root span still runs is refused. Read the errors before you activate: the call succeeds although some items were left out, and fails only when all were. If the code stops half way, go on from that step: the label and the queue exist, and a second one with the same name is refused.

A person who manages the queue and also rates can open the other answers. Ask them to rate first, or let a third person create the queue.

## Settings that decide whether the labels are blind

| Setting | Value for double review | Otherwise |
| --- | --- | --- |
| `annotations_required` | 2 | with 1, the item closes after the first person and there is no agreement to measure |
| `auto_assign` | true, `assignment_strategy` `manual` | with false, nobody but a manager can answer an unassigned item. `round_robin` and `load_balanced` give each item to one person, so a second answer never comes |
| roles of the people who label | `annotator` only | the role `reviewer` approves answers and cannot give one. A `reviewer` or `manager` can open everybody's answers, and an organization or workspace admin always can: ask them not to |
| `allow_notes` on the label | true | reasons get lost, or land in the item note, which the next person sees |
| `requires_review` | false | it adds an approval step (a plan feature). An approver accepts or returns answers, but does not choose between two |

## Where blind review leaks

An annotator does not see other answers in the label panel. They can still see them here:

- **Trace and span items.** The reviewer's page shows the whole span view: its **Annotations** tab lists what others answered and noted, its **Evals** tab what the judge said. Calls have no Annotations tab there, but they have the Evals tab. No setting hides them. For labels that must be blind, use dataset rows. Otherwise tell the reviewers not to open the two tabs, and report the round as "asked to work alone", not as blind.
- **The Notes box for the whole item.** Its text shows on the trace, and everybody who opens the item over MCP or the API gets it (`span_notes`). The reason belongs in the note under the label, or in a second label of type `text` ("Why").
- **The columns of a dataset row.** All of them are shown. Attach the judge after the labels are in, and leave out every column that hints at the answer: an earlier score, the expected answer, "picked because of a complaint". Keep those in a local file by `row_id`.
- **The export.** Every member of the workspace can download all answers with Export on the queue's page. Ask the raters not to.

## Check before you send the link

- `list_annotation_queue_items` returns as many items as you meant to add.
- The queue's row in `list_annotation_queues` shows status `active`, the right people and roles, 2 answers per item.
- Open one item with `get_annotation_item_detail`: can a person answer from `source_content` alone? When input or output is empty, the text sits on a child span: add that span instead.

Then give the user a message to forward: queue name and link, how many items, the time it takes, "answer alone, reason under the label and not in Notes, Cannot tell instead of a guess, do not press Skip", and the date. Skip marks the item as skipped for everybody.
