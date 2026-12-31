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
| [`futureagi-simulate`](skills/futureagi-simulate) | Test chat and voice agents with personas and scenarios on the platform, or locally with `agent-learn`, including red-teaming and replays. |
| [`futureagi-prompts`](skills/futureagi-prompts) | Move hardcoded prompts into versioned templates, fetch them by label at runtime, link them to traces, and change them safely. |
| [`futureagi-gateway`](skills/futureagi-gateway) | Route LLM traffic through Agent Command Center (fallbacks, caching, budgets, virtual keys, MCP/A2A) and add guardrails with gateway rules or Protect. |
| [`migrate-to-futureagi`](skills/migrate-to-futureagi) | Move from Langfuse, LangSmith, Braintrust, Arize/Phoenix, Raindrop, Helicone or OpenLLMetry: live cut-over, assets, parity checks, decommissioning. |

[CAPABILITIES.md](CAPABILITIES.md) lists what is covered, task by task, and where coverage is thin.

## What makes these different

- **Checked against what ships, not just what the docs say.** Every import, signature, default and header was confirmed against the published packages (`agent-learning-kit` 0.3.4, `fi-instrumentation-otel` 1.1.0, `futureagi` 0.6.13, `agentcc` 1.0.0) and the platform source. Where the docs and the code disagree, the skills say so and follow the code. Examples:
  - `register()` defaults to an *experiment* project, and instrumentors drop every span unless you pass `tracer_provider`.
  - `agentcc` with a `/v1` base URL calls `/v1/v1/...`.
  - `ai-evaluation`, `agent-opt` and `agent-simulate` are retired in favor of `agent-learning-kit`.
  - `futureagi` and `agent-learning-kit` can't share an environment.
- **The data plane is included.** The plugin bundles the hosted Future AGI MCP server (`https://api.futureagi.com/mcp`, OAuth, about 218 tools), so the agent can read traces, error clusters and eval results itself instead of asking you to look. Every skill still works over the SDK or REST API when MCP isn't connected.
- **Workflows, not reference dumps.** Each skill is a procedure with human checkpoints (metric sets, taxonomies, label moves, spend) and a verification step. Methodology is built in: decision first, cheapest valid evaluator, judges validated against people, paired comparisons, count before concluding.
- **Self-contained and safe.** Each skill installs on its own, with shared rules synced into every one. The skills never print secrets, and they ask before anything that spends credits or changes shared state.
- **Tested.** `scripts/validate.py` checks the skill format, links, line budgets, manifest versions and banned retired installs, and checks every docs URL against the live `llms.txt`. `tests/` imports and runs the documented snippets against the published packages in clean environments. CI runs both.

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

The repo ships `.codex-plugin/plugin.json` and `.cursor-plugin/plugin.json`. Both bundle the skills and the MCP server. For Cursor, until the plugin is listed in the marketplace, clone the repo into `~/.cursor/plugins/local/futureagi`. For Codex, add the MCP server separately (`[mcp_servers.futureagi]` with `url = "https://api.futureagi.com/mcp"`, then `codex mcp login futureagi`).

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
- "We're on Langfuse. Plan and run the migration."

## Repository layout

```
skills/<name>/SKILL.md          frontmatter (name, description) + the workflow
skills/<name>/references/*.md   detail loaded only when the workflow needs it
shared/                         ground rules + platform reference, synced into every skill
scripts/sync_shared.py          copy shared/ into each skill (run after editing shared/)
scripts/validate.py             format, links, budgets, manifests; --online checks docs URLs
tests/                          smoke tests that run documented snippets against published packages
evals/triggers.jsonl            prompts → expected skill, for checking skill routing
capabilities.json               task → skill map; scripts/capabilities.py generates CAPABILITIES.md
.claude-plugin/ .codex-plugin/ .cursor-plugin/ .mcp.json   plugin packaging
```

## Contributing and feedback

Read [AGENTS.md](AGENTS.md) for the authoring and review rules, and [CONTRIBUTING.md](CONTRIBUTING.md) for the workflow. If a skill gave wrong or outdated guidance, [open an issue](https://github.com/future-agi/skills/issues/new), or ask your agent to file one (the `futureagi` skill drafts it for your approval). Product bugs go to [future-agi/future-agi](https://github.com/future-agi/future-agi/issues).

## License

[Apache 2.0](LICENSE) © Future AGI
