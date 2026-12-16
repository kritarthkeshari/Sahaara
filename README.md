# Sahaara (CareBridge): FDE-style medicine care for parents who live far away

> **Status: discovery (week 1).** No product code yet. Code starts once the problem passes the discovery scorecard.

An earning child who lives in another city can't easily tell whether their ageing parents took their medicines. CareBridge sends parents Telegram reminders they answer with one tap (or a short Hindi or English reply), reads prescription photos into a schedule **that the child approves**, and alerts the child, and a relative only in a real emergency, when something needs attention.

Discovery was a **simulated customer engagement**: a fictional earner and parent, written from a persona brief. No real person was interviewed. See [docs/discovery/simulated-customer-brief.md](docs/discovery/simulated-customer-brief.md).

## Documents
| Document | What it is |
|---|---|
| [docs/SCOPE.md](docs/SCOPE.md) | The 2-week scope: features, architecture, data model, evals, guardrails, plan |
| [docs/discovery/](docs/discovery/README.md) | Discovery kit, desk research, hypotheses, session notes |
| [docs/COMPLIANCE.md](docs/COMPLIANCE.md) | Tracker against the FDE-style project guidelines |

## Planned stack
FastAPI + PostgreSQL (API and worker) · React (Vite) dashboard · Telegram Bot API · Claude Haiku 5.5 with structured outputs · Cloudflare R2 · Firebase phone login · Railway · GitHub Actions

## Run it locally (Docker only)
You need [Docker Desktop](https://www.docker.com/products/docker-desktop/) and git. No Python or Node on your machine.

```bash
git clone https://github.com/kritarthkeshari/Sahaara.git
cd Sahaara
docker compose up --build
```

- Dashboard: http://localhost:5173
- API docs: http://localhost:8000/docs
- Health check: http://localhost:8000/api/v1/health

Tests and lint:
```bash
docker compose run --rm api pytest
docker compose run --rm --no-deps api ruff check .
```

Stop with `docker compose down` (add `-v` to delete the local database). To change settings, copy `.env.example` to `.env`.

## Data and privacy
This repo contains **no real personal or health data**. Evals, seeds and the demo use synthetic data only.

_Setup instructions, the live URL, eval results and the architecture diagram will be added as they're built. Every number in this repo will come from measured logs or eval runs._
