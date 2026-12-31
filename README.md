<p align="center">
  <img src="assets/logo.png" alt="Future AGI" width="420" />
</p>

<h1 align="center">Future AGI Skills</h1>

<p align="center">
  <a href="https://agentskills.io">Agent Skills</a> that teach coding agents (Claude Code, Codex, Cursor, Gemini CLI, Copilot, opencode, and others) to trace, evaluate, simulate, guard and improve LLM apps and agents with <a href="https://futureagi.com">Future AGI</a>.
</p>

---

Install them, then ask your agent for what you want, for example *"add Future AGI tracing to this app"*, *"why is my agent failing in production?"* or *"set up evals and a CI gate"*. The agent loads the right skill and does the work the way a Future AGI engineer would. It verifies its own results along the way: it fetches the trace it just produced, it checks judges against human labels, and it compares variants on the same rows.

## Skills

| Skill | What it does |
| --- | --- |
| [`futureagi`](skills/futureagi) | Start here. A platform map, credentials, MCP setup, the concepts, self-hosting, docs access, and routing to the other skills. |
| [`futureagi-tracing`](skills/futureagi-tracing) | Instrument an app with traceAI (45+ Python and 35+ TypeScript integrations, Java, C#, raw OTLP), add sessions, users and prompt versions, mask PII, and **audit the traces it produces**. Also traces coding agents. |
| [`futureagi-evals`](skills/futureagi-evals) | Agree a metric set, choose the cheapest valid evaluator (72 local metrics, Turing templates, LLM judges, custom templates), run offline experiments and online eval tasks, calibrate judges with annotation queues, and gate CI. |
| [`futureagi-investigate`](skills/futureagi-investigate) | Debug production from the error feed, trace error analysis, traces, sessions and dashboards, through to a diagnosis with counts and a fix. |
| [`futureagi-agent-improvement`](skills/futureagi-agent-improvement) | The full loop: production failures → taxonomy → regression dataset → validated evaluators → fix or optimize (six optimizers) → experiment and simulation → gate → online watch. |
| [`futureagi-simulate`](skills/futureagi-simulate) | Test chat and voice agents with personas and scenarios on the platform, or locally with `agent-learn`, including replays. |
| [`futureagi-prompts`](skills/futureagi-prompts) | Move hardcoded prompts into versioned templates, fetch them by label at runtime, link them to traces, and change them safely. |
| [`futureagi-gateway`](skills/futureagi-gateway) | Route LLM traffic through Agent Command Center (fallbacks, caching, budgets, virtual keys, MCP/A2A) and add guardrails with gateway rules or Protect. |
| [`futureagi-sql-analytics`](skills/futureagi-sql-analytics) | Get counts, shares, rankings, percentiles and before/after comparisons out of production traces with SQL, and check each number a second way. |
| [`futureagi-monitoring`](skills/futureagi-monitoring) | Alerts, online scoring and dashboards for a live app: a threshold replayed on your own data, and proof that the alert arrives. |
| [`futureagi-reduce-cost`](skills/futureagi-reduce-cost) | Make an LLM app cheaper or faster, and prove that quality held. |
| [`futureagi-voice`](skills/futureagi-voice) | Find why voice calls go wrong (slow replies, dead air, interruptions, misheard words), score the recording, test with accents and noise, and compare agent versions on Vapi, Retell, LiveKit, Pipecat or phone. |
| [`futureagi-human-review`](skills/futureagi-human-review) | Human labels you can trust: label scheme, annotation queues with blind double review, agreement, settling disagreements, checking an LLM judge against people, golden dataset export. |
| [`futureagi-red-team`](skills/futureagi-red-team) | Attack your own agent safely: threat list from its tools and data, prompt injection (also through documents and tool results), leaks, tool misuse and policy breaks, graded by what the agent did, with a regression set that stays. |
| [`futureagi-epoch-auto-fix`](skills/futureagi-epoch-auto-fix) | Turn failures into a tested fix: failing runs, Error Feed issues or real conversations become scenarios, an Epoch (or your own patch) is checked on held-back and must-pass cases, and the winner ships as a pull request, with the cost agreed in dollars first. |
| [`futureagi-skills-registry`](skills/futureagi-skills-registry) | Release your team's agent skills like software: publish from a repository, test, move the production label, see which agents load which version, find unused skills, and roll back. |
| [`futureagi-coding-agent-audit`](skills/futureagi-coding-agent-audit) | See what Claude Code, Codex, Cursor and Gemini CLI really do: wasted tokens, repeated failures, unused or harmful skills and MCP servers. Fix one thing at a time and prove it before and after, with code and prompts kept private. |
| [`futureagi-mcp-testing`](skills/futureagi-mcp-testing) | Test an MCP server or any agent tool list with real coding agents: labelled requests, seeded data, headless Claude Code and Codex runs, first-choice accuracy, task success, tokens and **unwanted writes**, then fix, compare and gate CI. |
| [`migrate-to-futureagi`](skills/migrate-to-futureagi) | Move from Langfuse, LangSmith, Braintrust, Arize/Phoenix, Raindrop, Helicone or OpenLLMetry: live cut-over, assets, parity checks, decommissioning. |

[CAPABILITIES.md](CAPABILITIES.md) lists what is covered, task by task, and where coverage is thin.

## What makes these different

- **Checked against what ships, not just what the docs say.** Every import, signature, default and header was confirmed against the published packages and the platform source, and the skills name the version where a claim depends on it. Where the docs and the code disagree, the skills say so and follow the code. Examples:
  - `register()` defaults to an *experiment* project, and instrumentors drop every span unless you pass `tracer_provider`.
  - `agentcc` with a `/v1` base URL calls `/v1/v1/...`.
  - `ai-evaluation`, `agent-opt` and `agent-simulate` are retired in favor of `agent-learning-kit`.
  - `futureagi` and `agent-learning-kit` can't share an environment.
- **The data plane is included.** The plugin bundles the hosted Future AGI MCP server (`https://api.futureagi.com/mcp`, OAuth): the common tools up front, every other one a search away, so the agent can read traces, error clusters and eval results itself instead of asking you to look. Every skill still works over the SDK or REST API when MCP isn't connected.
- **Workflows, not reference dumps.** Each skill is a procedure with human checkpoints (metric sets, taxonomies, label moves, spend) and a verification step. Methodology is built in: decision first, cheapest valid evaluator, judges validated against people, paired comparisons, count before concluding.
- **Self-contained and safe.** Each skill installs on its own, with shared rules synced into every one. The skills never print secrets, and they ask before anything that spends credits or changes shared state.
- **Tested.** `scripts/validate.py` checks the skill format, links, line budgets, manifest versions, MCP tool names and banned retired installs, and checks every docs URL against the live `llms.txt`. `tests/` runs the documented snippets against the published packages in clean environments, and the skills' own scripts on made-up data. CI runs both.

## Install

### Claude Code (plugin: skills + MCP server)

```
/plugin marketplace add future-agi/skills
/plugin install futureagi@future-agi
```

Then run `/mcp` to sign in to Future AGI (OAuth in the browser, no API key needed).

### Any agent (`npx skills`)

Uses the [skills CLI](https://github.com/vercel-labs/skills):

```bash
npx skills add future-agi/skills                                # pick skills and agents interactively
npx skills add future-agi/skills --skill futureagi-tracing --agent claude-code
npx skills add future-agi/skills --list
```

### GitHub CLI

```bash
gh skill install future-agi/skills futureagi --agent claude-code    # claude-code | codex | cursor | gemini | ...
```

### Codex and Cursor plugins

The repo ships `.codex-plugin/plugin.json` and `.cursor-plugin/plugin.json`. Both bundle the skills and the MCP server. For Cursor, until the plugin is listed in the marketplace, clone the repo into `~/.cursor/plugins/local/futureagi`. For Codex, run `codex plugin marketplace add future-agi/skills`, `codex plugin add futureagi@future-agi` and `codex mcp login futureagi`.

### If Claude Code picks the wrong skill

Claude Code gives its list of skills 1% of the context window, and its built-in skills come first. On a 200K window the newest models have no room left (checked with Claude Code 2.1.322), so Claude sees only the names of all other skills, ours included. The names are chosen for that, and each skill says which other skill to load when it is the wrong one. If the choice is still wrong, name the skill yourself, for example `/futureagi-sql-analytics`.

### Manual

```bash
git clone https://github.com/future-agi/skills future-agi-skills
cd your-project
../future-agi-skills/install.sh --agent claude            # copies into ./.agents/skills and links .claude/skills
../future-agi-skills/install.sh --global --link           # ~/.agents/skills, symlinked so `git pull` updates them
../future-agi-skills/install.sh --skill futureagi-evals   # just one
```

## Prerequisites

- A Future AGI account (https://app.futureagi.com), or a [self-hosted instance](skills/futureagi/references/self-hosting.md).
- For SDK and CLI work: `FI_API_KEY` and `FI_SECRET_KEY` from **Settings → API Keys** in your shell or `.env`. Don't paste them into the chat; the skills never ask you to.
- Recommended: the Future AGI MCP server connected to your agent ([setup per client](skills/futureagi/references/mcp-setup.md)).

## Example requests

- "Instrument our LangGraph agent with Future AGI and make sure sessions and users show up."
- "Our support bot started refusing refunds it should approve. Find out why."
- "Build a regression dataset from last week's failures and gate PRs on it."
- "Calibrate our groundedness judge against the team's labels before we trust it."
- "Run 50 simulated angry customers against the new prompt version and compare it with production."
- "Move our hardcoded prompts into Future AGI with Production and Staging labels."
- "Put the gateway in front of our OpenAI calls with an Anthropic fallback and a $500/month budget."
- "Our LLM bill is too high. What should we cut first, without making the answers worse?"
- "Page me on Slack when the error rate of the support agent goes over 5%."
- "Is it the retriever or the prompt? The bot quotes last year's return policy."
- "Red-team our support agent before we launch it next week."
- "Why does Claude Code eat so many tokens in this repo?"
- "Agents keep picking the wrong tool from our MCP server. Find out why and fix it."
- "We're on Langfuse. Plan and run the migration."

## Repository layout

```
skills/<name>/SKILL.md          frontmatter (name, description) + the workflow
skills/<name>/references/*.md   detail loaded only when the workflow needs it
shared/                         ground rules + platform reference, synced into every skill
scripts/sync_shared.py          copy shared/ into each skill (run after editing shared/)
scripts/validate.py             format, links, budgets, manifests, MCP tool names; --online checks docs URLs
tests/                          smoke tests that run documented snippets against published packages, and the skills' scripts
evals/triggers.jsonl            prompts → expected skill
evals/run_triggers.py           checks the routing with real Claude Code runs (costs model tokens)
capabilities.json               task → skill map; scripts/capabilities.py generates CAPABILITIES.md
.claude-plugin/ .codex-plugin/ .cursor-plugin/ .mcp.json   plugin packaging
```

## Contributing and feedback

Read [AGENTS.md](AGENTS.md) for the authoring and review rules, and [CONTRIBUTING.md](CONTRIBUTING.md) for the workflow. If a skill gave wrong or outdated guidance, [open an issue](https://github.com/future-agi/skills/issues/new), or ask your agent to file one (the `futureagi` skill drafts it for your approval). Product bugs go to [future-agi/future-agi](https://github.com/future-agi/future-agi/issues).

## License

[Apache 2.0](LICENSE) © Future AGI
