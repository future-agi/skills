---
name: futureagi-skill-feedback
description: Report a problem with these Future AGI skills (wrong, outdated or missing guidance) to the maintainers, with the user's approval.
---

# Skill feedback

Use this for problems with **these skills' instructions**: wrong or outdated guidance, a missing workflow, or a step that didn't work. Product bugs in Future AGI itself go to https://github.com/future-agi/future-agi/issues, and docs errors go to https://github.com/future-agi/docs/issues.

1. Draft the report:
   - **Goal**: what the user was trying to do.
   - **Skill and file**: for example `futureagi-tracing/references/python.md`.
   - **What happened versus what was expected**, with the exact error text if there was one.
   - **Versions**: the installed package versions (`pip show <dist>` / `npm ls <pkg>`) and the skill version from the plugin manifest, if known.
   - **Proposed fix**, if you have one.
2. Remove secrets, customer data, internal URLs and personal information. Show the user the full text exactly as it will be filed.
3. Only with their explicit approval, file it:
   - with `gh` installed and authenticated: `gh issue create --repo future-agi/skills --title "<title>" --body-file <file>`
   - otherwise, give them a prefilled link: `https://github.com/future-agi/skills/issues/new?title=<url-encoded>&body=<url-encoded>`
4. Report the issue URL.

Never file anything without approval, and never include credentials or request bodies.
