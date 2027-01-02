---
name: futureagi-skills-registry
description: Release a team's agent skills (SKILL.md folders) with the Future AGI skills library - publish, version, test, promote, roll back, load at runtime. Use to tag, find, pull or delete a library skill, see which agents use which version, or for agent contexts.
---

# Future AGI skills library

You release skills the way a team releases software: a version that is checked and tested, a label that moves with a yes, and proof that agents load it. The work ends when you can name the version, its digest, where each label points, and which agents received it.

**Another job?** Load that skill instead, if it is installed - prompts: `futureagi-prompts`; whether a skill helps your own coding agent: `futureagi-coding-agent-audit`; Falcon AI's own skills: no skill, they are made in the app.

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

- publishing skill folders from git by hand or in CI, and installing library skills into a repository with a lock file: [references/repository-and-ci.md](references/repository-and-ci.md)
- testing a version against production before the label moves, and attaching the result to the release: [references/test-before-promote.md](references/test-before-promote.md)
- loading a skill in an app so that loads are recorded, who runs which version, stale and unused skills, files nobody reads: [references/loads-and-usage.md](references/loads-and-usage.md)
- credentials, MCP/SDK/REST access, packages, docs access: [references/platform.md](references/platform.md)

## How it works

- A **version** never changes. A **label** points at one version. An agent that asks for a label gets the version under it at its next fetch.
- No label and no version means `production`. A missing label is an error (`label_not_found`), never the newest version. `latest` always means the newest version and cannot be set.
- **Publishing alone changes nothing for agents**, except those that ask for `latest`. `production` is protected on every new skill: only a workspace admin, or an organization admin or owner, moves it, with a key that belongs to a person. One admin can do that alone: the server asks for no test and no second person.
- **Fetch, load and use are three things.** A fetch is a download. A load is reported by the app in a trace. Neither proves that the agent followed the skill.

## 1. Read the state first

1. Call `whoami` (workspace and role), then `list_skills` with `search` (name, description, tags) or `content_search` (text in the files, newest versions only). If a tool is not in your list (the skill tools are not in the short default list), find it with `search_tools`, or connect with `?toolsets=core,skills`. Keep `id`, `latest_version`, `labels`, `protected_label_names`, `release_revision` and `fetches_7d`. An `AGENTS.md` bundle is an agent context: use `list_agent_contexts`.
2. Write `fetches_7d` down **before** you open files. Each `get_skill` and `read_skill_file` call of yours counts as a fetch, and from then on you are one of the clients that "cannot report loads".
3. `list_skill_versions` gives number, `id`, `digest`, note, author and labels of each version, and counts no fetch.
4. To compare two versions, call `get_skill` for each and read only the files whose `sha256` differs. With API keys, one REST call returns both texts of every changed file: `GET /model-hub/skills/{id}/compare/?from=6&to=7` (numbers, not labels).

Show the state in one line: `refund-policy: production v6, review v7, newest v7, production is protected`.

## 2. Publish

**From a git repository, use the script.** Over MCP you write each changed file out again, and one wrong word is stored unseen. [scripts/skills_repo.py](scripts/skills_repo.py) sends the committed bytes, puts the commit in the version note, and stops when somebody edited the skill in the app or a file seems to hold a key:

```bash
python3 scripts/skills_repo.py push path/to/skills/* --dry-run        # path of the script inside this skill
python3 scripts/skills_repo.py push path/to/skills/* --label review   # after the yes; never production
```

**A small change to a library skill, or no API keys: `publish_skill`.**

1. `files` is the whole skill: a file you leave out is gone from the new version. Send a file that you do not change as `{path, sha256}`, with the hash from `get_skill`. On `file_refs_disabled` this server wants the text: read the file to `eof` and send it as it is. `SKILL.md` always goes as `content`.
2. Call it with `dry_run: true`. `changes` holds counts only: `removed` above 0 means you forgot a file or you delete one, and `modified` must be the number of files you meant to change. Warnings come back as `warnings_unacknowledged`: show them, then repeat with `acknowledge_warnings: true` if the user accepts. Never accept `secret_suspected`: take the value out.
3. After the yes, publish with `expected_digest` (`candidate_digest` of the dry run), a `note` that says why, and `expected_head_version` and `expected_head_digest` **of the version you read and edited** (both null for a new skill). Do not copy them from the dry run: it names the newest version, so a colleague's edit in between is overwritten without an error. `stale_base` means that this happened: compare, do not force.
4. Compare the `sha256` of each changed file in `get_skill` with your text.

`unchanged: true` means that the same content is already the newest version. Your new `note` was dropped. `tags`, here and in `update_skill_tags`, replace the whole list: send the old ones too.

## 3. Test before you promote

Do 1 always, then each one that fits the change. Compare with the version in production, and keep the numbers for the release note. Steps: [references/test-before-promote.md](references/test-before-promote.md).

1. **Every change:** the dry run has no errors, and you read the diff.
2. **A changed description:** does the skill still load for the right requests and stay quiet for near misses?
3. **Changed instructions:** the same cases on both versions, checked with text rules first and a judge second.
4. **A skill that a connected agent uses:** attach the version to a new agent version and run its environment (`futureagi-simulate`).

The server does not stop an untested version. Say it plainly when there is no test.

## 4. Promote

1. **Who gets it?** `get_skill_usage` with `resource_id`, `group_by: "agent"`, and `from` (a week back) and `to` in UTC. Take `to` from `date -u`: an old time hides the newest loads, a future one is refused.
   - A row with `requested_versions` asked for a number, itself or through an agent context, and **will not follow the label**.
   - `diagnosis.state: "partially_recording"` means the table is incomplete: some clients that fetch the skill cannot report loads (`diagnosis.consumers` has the channel, not the name: a row `mcp` or `api` without `sdk_version` can be your own reads. Names: REST `GET /model-hub/skills/{id}/usage/?days=7`).
   - `used_by` above 0 in `list_skills`: connected agents have the skill attached, also without any load. `library_skills` in `get_agent_version` says "Follows production" or "Pinned".
   - An agent context keeps its exact version until the context itself is released again, even when it asked for a label: `descriptor.links` in `get_agent_context_snapshot`, or all contexts at once with REST `GET /model-hub/skills/{id}/context-dependents/`.
2. Show the user the diff, the test numbers, the agents that change and those that do not. Ask for the yes.
3. `set_skill_label` with `skill_id`, `label`, `version` (the tested number), `expected_version` (where the label was when you showed it, null if new), `expected_release_revision` (from the same `list_skills` answer), `expected_digest` (of the tested version) and a `note`. `release_conflict` or `label_conflict` means somebody moved it: stop and show what changed. Do not fetch new values and send it again without a new yes.
4. **Not an admin?** Do not try again with another key. Let the user send a request in the app: **Skills > Reviews > Request release**. Only if your list has `preview_skill_release_request` (older servers; `search_tools` does not find it on newer ones), you can do it: call it with `resource_id` (the skill), `kind: "skill"`, `label` and `candidate_version_id` (the UUID, not the number), and show it. After the yes, call `submit_skill_release_request` with that `packet` unchanged, its `fingerprint` as `expected_fingerprint`, `recipient_ids` and a new UUID as `idempotency_key`.
   - The reviewer is somebody else than the sender, and must be a **workspace admin, or an organization admin or owner**. A member can approve, but then nobody can release it in the app. No list shows the roles, so ask the user who is one.
   - Reviewer IDs: REST `GET /model-hub/skills/release-requests/options/?kind=skill&resource_id=...&candidate_version_id=...`. Without API keys, take the ID from `created_by` in `list_skill_versions` if that person has published before, or let the user send the request in the app (**Skills > Reviews > Request release**).

To take an unprotected label off, use `replace_skill_version_labels` with the full list the version keeps, protected labels included. It refuses to remove a protected one (`protected_labels_not_settable`): an admin does that on the **Versions** tab, or with REST `DELETE /model-hub/skills/{id}/labels/production/` (body: `expected_version`, `expected_release_revision`). From then on every agent that asks for `production` gets a 404: say so before the yes.

## 5. Prove that agents have it

Wait for real traffic, then call `get_skill_usage` with `group_by: "agent"` and `from` set to the time of the move. Do not trust `get_latest_skill_load` alone: it shows one load, and another agent can still run the old version. With API keys, one REST call names the reason for each agent: `GET /model-hub/skills/comparison/?resource_id=...&label=production&window=7d`, then `adoption[].not_moved_reason` ([values](references/loads-and-usage.md)). "The agent still does the old thing" has these causes, in this order:

1. The label never moved: the new version is only `latest`.
2. The agent is pinned (`requested_versions`), or gets the skill through an agent context that pins it.
3. The skill was copied into a repository. Copies change only with `fagi skills update` and a merge.
4. The app read the skill once at start, or the conversation began before the move.
5. It loads the new version and does not follow it. That is a text problem: open a trace.

`load: null` with `fetch.can_record: false` means the client cannot report loads, not that nobody uses the skill.

## 6. Roll back

1. Find the last good version: `get_skill_usage` with `resource_id` and `projection: "series"` lists every label move of up to 30 days in `markers` (older moves: REST `labels/history/`). `move.from_version` is only the last step, so after a rollback it names the **bad** version. "Newest minus one" is a guess.
2. Move the label back with `set_skill_label`, the same guards as a promotion and the reason in `note`. Do not publish the old text as a new version. The REST route `labels/production/rollback/` does **not** move a protected label: it opens a release request and waits for a second person. In an incident an admin uses `set_skill_label`.
3. Before the move, check that what the old version relies on still exists: tool names and arguments, scripts, other skills it names. Otherwise the rollback only changes the failure.
4. Pinned agents, contexts and installed copies do not roll back with the label. Name them.
5. Confirm the load, then turn the failure into a test case for the next version.

## What no tool does

| Request | Say this, and offer this |
| --- | --- |
| Delete a skill or a version for good | Not possible. Archiving on the Skills page keeps the history, and every agent that still asks for the skill gets a 404: show first who loads it. It is refused (`skill_in_use`) while a connected agent has the skill attached. If a key is in a published version, replace the key at its provider first |
| Rename a skill, or edit an old version or note | Not possible. Publish under the new name, move the agents, archive the old one; the history stays with the old name |
| Approve or withdraw a release request | The reviewer decides under **Skills > Reviews**; never approve for somebody. There is no withdraw |
| "Was my request approved?" | **Skills > Reviews > My requests**, or REST `GET /model-hub/skills/release-requests/` with that person's own key |
| Protect another label, such as `staging` | An admin does it on the skill's page, or with REST `PUT /model-hub/skills/{id}/label-protection/` (`protected_label_names` is the full list: keep `production` in it; `expected_release_revision`) |
| Promote at a set time or at a score | No such rule. A CI job can publish and test; a person moves `production` |
| Tell me when a label moves | A webhook (`skill.label.moved`), not in the docs. An admin adds it under **Skills > Webhooks**, where the signing secret is shown once. Prefer that to REST `POST /model-hub/skills/webhooks/`, whose answer would put the secret in the chat |
| Change the `AGENTS.md` of an agent context | Edit and publish it in the app |

## Report

Give the state line before and after, the digest, what changed, the test result or "not tested", which agents load the new version with trace counts and the time window, who stays behind and why, and the exact label move that undoes it.
