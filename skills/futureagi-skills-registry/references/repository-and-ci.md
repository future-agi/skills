---
name: futureagi-skills-repository-and-ci
description: Publish skill folders from a git repository to the Future AGI skills library by hand or in CI, keep commit and version linked, and install library skills into a repository with a lock file and a drift check.
---

# Skills between a repository and the library

Decide first which side is the source of truth. Two sources end in lost edits.

| Source of truth | Direction | Tool |
| --- | --- | --- |
| The repository (reviewed pull requests) | folder to library | [skills_repo.py](../scripts/skills_repo.py) of this skill |
| The library (people edit in the app) | library to `.claude/skills` and other hosts | `fagi skills` |

## Publish from the repository

The script needs Python 3.9 and `FI_API_KEY`, `FI_SECRET_KEY` (and `FI_WORKSPACE_ID` when the key covers several workspaces). It has no packages to install.

```bash
python3 scripts/skills_repo.py diff skills/refund-policy                    # my folder against production
python3 scripts/skills_repo.py diff skills/refund-policy --label review     # or --version 6
python3 scripts/skills_repo.py push skills/* --dry-run                      # server checks, writes nothing
python3 scripts/skills_repo.py push skills/* --label review                 # new versions, label review moves
```

- It sends only files that git tracks. `--exclude 'evals/*'` leaves test cases out: a skill that ships its own expected answers cannot be tested fairly.
- The version note is the last commit subject of the folder plus `[git <commit>]`. That is how you go from a version in a trace back to the commit.
- It stops (exit 2) when the newest version has no such mark, or its commit is not in your branch. Somebody edited the skill in the app, or you are on an old branch. Run `diff --version N`, bring the change into git, then push with `--replace-newer`. The first push of a skill that people made in the app needs this once. So does a version pushed from a branch that was squashed later: push from `main` only.
- It never moves a protected label. That stays a decision of a person.
- It refuses a file that seems to hold a key, also with `--accept-warnings`. Rewrite an example so that it does not look like a real key.
- `diff` exits 1 when files differ, so it also answers "is this repo the same as production?" in CI. It compares hashes first: a daily check does not make an unused skill look used.
- A folder that you delete or rename in git stays in the library under its old name. Archive it on the Skills page.

## What the server checks

Errors stop the publish. Warnings stop it until they are accepted (`--accept-warnings`, or `acknowledge_warnings: true` over MCP).

| Code | Fix |
| --- | --- |
| `metadata_invalid` (error) | Values under `metadata` must be text: `version: "1.0"`, not `version: 1.0` |
| `shell_substitution` (error) | Remove an exclamation mark directly before inline code or a code fence in `SKILL.md`: Claude Code runs it when the skill loads |
| `skill_md_nested` (error) | Only one `SKILL.md`, in the top folder |
| `frontmatter_duplicate_key` (error) | One of two equal keys was silently ignored until now. Keep the right one |
| `name_invalid`, `description_too_long` (errors) | Lowercase letters, digits and single hyphens, at most 64; description at most 1,024 characters |
| `secret_suspected` (warning) | Take the value out, also when it looks like an example. A published version cannot be edited later, so never accept this one |
| `link_broken` (warning) | A linked file is not in the skill: often a file that git ignores |
| `frontmatter_unknown_key` (warning) | Portable keys are `name`, `description`, `license`, `compatibility`, `metadata`, `allowed-tools`. Put your own data under `metadata` |
| `skill_md_long`, `skill_md_tokens` (warnings) | Over 500 lines or about 5,000 tokens: move detail into `references/` |

Text files only: images and other binary files cannot be stored, and scripts lose their executable bit. Limits: https://docs.futureagi.com/docs/skills/reference/limits

## In CI

Copy the script into the repository. Use the key of the organization (a system key): it can publish and move `review`, and it cannot move `production`, even by mistake.

```yaml
name: skills
on:
  pull_request: {paths: ["skills/**"]}
  push: {branches: [main], paths: ["skills/**"]}
jobs:
  skills:
    runs-on: ubuntu-latest
    env:
      FI_API_KEY: ${{ secrets.FI_API_KEY }}
      FI_SECRET_KEY: ${{ secrets.FI_SECRET_KEY }}
      FI_WORKSPACE_ID: ${{ vars.FI_WORKSPACE_ID }}    # without it, a key for several workspaces publishes where the server chooses
    steps:
      - uses: actions/checkout@v4
        with: {fetch-depth: 0}          # the script compares commits
      - run: python3 scripts/skills_repo.py push skills/* --dry-run
      - if: github.event_name == 'push'
        run: python3 scripts/skills_repo.py push skills/* --label review
```

A new version then waits under `review`. Test it, and let a person move `production`. Pull requests from forks get no secrets, so the check fails there.

`fagi api skills publish --dry-run` is **not** this check: the CLI flag only prints the request and never asks the server. Send `"dry_run": true` inside `--data-file` for the real one. In the Python SDK 0.9.0, `client.skills.publish()` has no `dry_run` or `expected_head_*` arguments, although the docs list them: pass them in `extra_body={...}`.

## Install from the library into a repository

`npm install -g @future-agi/cli` (checked with 0.3.1; `fagi skills` is a preview). It works with the ordinary key pair.

```bash
fagi skills init --host claude,codex --no-input
fagi skills add refund-policy --label production      # or --version 6
fagi skills sync --dry-run                            # then: sync --yes --quiescent, and commit what it prints
fagi skills verify                                    # CI: exit 5 when an installed file was changed
fagi skills update --check                            # exit 5 when the label has moved since
```

- `--quiescent` states that no coding agent session is open in this repository. You are one if you work there: say so, and let the user run it or start a new session after it.
- The CLI prefers `FI_CONTEXT_CREDENTIAL` when it is set. If that key grants only the label `production`, `--version 6` answers `version_not_found`.
- The lock keeps the version. A label move reaches these copies only through `fagi skills update` and a merge, so a rollback in the library does **not** roll them back.
- `sync` stops on files that somebody edited by hand. Bring the edit into the library first; `--force` deletes it.
- Installed files are no proof that the coding agent loads them.
- One skill to read, no lock wanted: `get_skill`, then `read_skill_file` for each path, write the files and compare `sha256`.

Docs: https://docs.futureagi.com/docs/cli/skills
