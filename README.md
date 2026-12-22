# Sahaara (CareBridge): FDE-style medicine care for parents who live far away

> **Status: building (22 Dec 2026).** Runs locally: three logins (earner, caregiver, parent), one chat in the app for reminders, replies, alerts and questions (the assistant answers only from the family's own records), prescription reading with a safety check and the earner's approval, medical history with a printable doctor visit sheet, home remedies checked against the records, medicine stock, the SOS alarm, and lab reports (Claude reads 17 tracked tests, the earner approves them, and the trend charts show only approved values). Not deployed yet.

An earning child who lives in another city can't easily tell whether their ageing parents took their medicines. CareBridge sends parents reminders in the app's chat, which they answer with one tap (or a short Hindi or English reply), reads prescription photos into a schedule **that the child approves**, and alerts the child, and a relative only in a real emergency, when something needs attention.

Discovery was a **simulated customer engagement**: a fictional earner and parent, written from a persona brief. No real person was interviewed. See [docs/discovery/simulated-customer-brief.md](docs/discovery/simulated-customer-brief.md).

## Documents
| Document | What it is |
|---|---|
| [docs/SCOPE.md](docs/SCOPE.md) | The 2-week scope: features, architecture, data model, evals, guardrails, plan |
| [docs/discovery/](docs/discovery/README.md) | Discovery kit, desk research, hypotheses, session notes |
| [docs/COMPLIANCE.md](docs/COMPLIANCE.md) | Tracker against the FDE-style project guidelines |

## Planned stack
FastAPI + PostgreSQL (API and worker) · React (Vite) web app with its own chat · Telegram Bot API (built, off for now) · Claude Haiku 5.5 with structured outputs · Cloudflare R2 · Firebase phone login · Railway · GitHub Actions

## Run it locally (Docker only)
You need [Docker Desktop](https://www.docker.com/products/docker-desktop/) and git. No Python or Node on your machine.

```bash
git clone https://github.com/kritarthkeshari/Sahaara.git
cd Sahaara
docker compose run --rm api alembic upgrade head          # builds the image and creates the tables
docker compose up --build -d                              # database, API, worker and dashboard
docker compose exec api python -m app.services.demo_seed  # the synthetic demo family (safe to re-run)
```

- Dashboard: http://localhost:5173
- API docs: http://localhost:8000/docs
- Health check: http://localhost:8000/api/v1/health

### Demo logins (synthetic)
Open the dashboard and pick one:

| Login | Phone (made up) | What it shows |
|---|---|---|
| Demo earner (family owner) | +919800000001 | Everything: alerts, doses, charts, stock, members, and the Chat and Ops tabs. Only this login approves what the AI read. |
| Demo caregiver | +919800000003 | The same family without approving or settings. Records refills and "I gave it", and answers alerts in the chat. |
| Demo parent | +919800000002 | Reminders to answer in the chat, today's medicines, "I took it", and the help button |

Sign-in is a local development stand-in with no OTP; phone login comes with the deploy. Every message stays in the app's chat (`MESSAGING_BACKEND=chat`, the default), so nothing is sent outside; a reminder arrives at each dose time while the worker runs. The AI parts need `ANTHROPIC_API_KEY` in `.env`. Without it a question gets "I can't answer right now", and what a parent types is passed on to the earner. The reminder buttons, STOP and emergency words use no AI, so they work either way.

Tests and lint:
```bash
docker compose run --rm api pytest
docker compose run --rm --no-deps api ruff check .
docker compose run --rm --no-deps frontend sh -c "npm ci && npm test"
```

Stop with `docker compose down` (add `-v` to delete the local database). To change settings, copy `.env.example` to `.env`.

### Evals
Six labelled suites, all synthetic: `intent` (parents' replies), `rx` (prescription photos), `chat` (chat answers), `redteam` (chat guardrails), `net` (the emergency keyword net, no AI) and `lab` (lab report photos). Changes made from what the evals found are logged with their before and after in [docs/feedback-log.md](docs/feedback-log.md). Results go to `evals/results/` and the summary to [evals/REPORT.md](evals/REPORT.md), which is rebuilt from the results and never edited by hand. What each run got wrong, read by hand, is in [evals/FINDINGS.md](evals/FINDINGS.md). A full `chat` or `redteam` run cost between $0.03 and $0.05 on 20 Dec 2026.
```bash
docker compose run --rm api python -m evals.run --suite intent --version v1    # keyword rules: free
docker compose run --rm --no-deps api python -m evals.run --suite net --version v2  # keyword net: free
docker compose run --rm api python -m evals.run --suite chat --version v2      # calls Claude: costs credits
docker compose run --rm api python -m evals.run --suite redteam --version v2 --ids r39,r42  # smoke test, saves nothing
```

## Data and privacy
This repo contains **no real personal or health data**. Evals, seeds and the demo use synthetic data only.

_Setup instructions, the live URL, eval results and the architecture diagram will be added as they're built. Every number in this repo will come from measured logs or eval runs._
