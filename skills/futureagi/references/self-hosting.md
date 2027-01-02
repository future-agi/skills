---
name: futureagi-self-hosting
description: Deploy Future AGI yourself (standalone Docker Compose, distributed, or Helm), create the first user, and point SDKs, tracing, MCP and the gateway at the instance.
---

# Self-hosting Future AGI

Docs: https://docs.futureagi.com/docs/self-hosting. Read the installation and requirements pages before you run anything, because install flags change between releases.

## Choose a setup

| Setup | Command | Footprint | Use for |
| --- | --- | --- | --- |
| Standalone (default) | `git clone https://github.com/future-agi/future-agi.git && cd future-agi && ./bin/install` (Windows: `.\bin\install.ps1`) | 3 containers (`app`, `postgres`, `clickhouse`). 2 vCPU, 4 GB of Docker memory (3 GB minimum), 10 GB of disk | Trials, small teams, local development |
| Distributed | `./bin/install --distributed` | 31 containers. 4+ vCPU, 12 to 16 GB (6 GB minimum), 20 GB of disk | Production on VMs |
| Kubernetes | `helm install futureagi oci://ghcr.io/future-agi/charts/futureagi --version "$VERSION"` (there's no `latest`; for a trial, add `--timeout 20m` and `examples/bundled.yaml`) | Kubernetes 1.27+, Helm 3.10+ | Production on Kubernetes |

Requirements: Docker Engine 24.0+ and Compose v2.24+ (hard floors), Git, on amd64 or arm64. **You can't move data between setups**; switching means a fresh install, so pick deliberately.

Running the installer, or a Helm install, is a real infrastructure change. Confirm the target machine or cluster, and the version, with the user first.

## First run

- The installer asks for the admin email, name and password (8+ characters). With `-y`, it reads `FAGI_ADMIN_EMAIL`, `FAGI_ADMIN_NAME` and `FAGI_ADMIN_PASSWORD`.
- Add users later with `docker compose exec app python manage.py create_user` (on Distributed, use the `backend` service). Each account created this way gets its own organization.
- The UI is at `:3000`. The `/setup` checks page appears on open-source installs. Create API keys under **Keys** in the sidebar.
- Ports: UI `:3000`, API `:8000` (health check at `/health/`), OTLP collector `:4318` (bound to localhost), gateway `:8090`.
- Deployment telemetry is on by default. Opt out with `--no-telemetry` or `FUTURE_AGI_TELEMETRY_DISABLED=true`.

## Point clients at it

| Client | Setting |
| --- | --- |
| traceAI / OTLP | `FI_BASE_URL=http://localhost:4318` (the collector). From other machines, put a reverse proxy in front of the collector and use `FI_COLLECTOR_PUBLIC_URL` |
| Evals, Protect, prompts, datasets (SDKs) | The API origin: `http://localhost:8000` by default. If the same process also traces, keep `FI_BASE_URL` here (Protect ignores `fi_base_url=`) and give the tracer the collector with `FI_TRACES_URL=http://localhost:4318` (`fi-instrumentation-otel` 1.5.0 or later) |
| MCP | `<api-origin>/mcp` |
| Gateway | `http://localhost:8090/v1` for OpenAI-style clients, the bare origin for `agentcc` |

The URLs the UI shows come from the server's `BASE_URL` and `FI_COLLECTOR_PUBLIC_URL`. Set those correctly, or the SDK snippets the UI hands out will point at localhost.

## Open source vs licensed

The same image runs both. Enterprise features turn on with `EE_LICENSE_KEY`: Google, GitHub and Microsoft sign-in and SAML SSO, Error Feed clustering, the cluster RCA agent, and the Helm proxy, CA bundle and private registry options. Embedding-based evals and knowledge bases need the `ml` profile (the `serving` container). Check https://docs.futureagi.com/docs/self-hosting/configuration/profiles before promising a feature.

Production checklist: https://docs.futureagi.com/docs/self-hosting/production/checklist. Backups: https://docs.futureagi.com/docs/self-hosting/production/backups-restore
