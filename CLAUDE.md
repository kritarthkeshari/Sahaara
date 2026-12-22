# CareBridge (Sahaara): project rules

The project is graded against the **FDE-style project guidelines for freshers** (source: `C:\Users\Kritarth\Desktop\FDE-style project guidelines for freshers - 3 week program.docx`). **Every plan, design choice, piece of code and document must keep the project compliant.** The scope is [docs/SCOPE.md](docs/SCOPE.md). Compliance status is tracked in [docs/COMPLIANCE.md](docs/COMPLIANCE.md); update it whenever a requirement moves forward.

Before proposing or building anything, check it against the rules below. If a request would break one, say so plainly and suggest a compliant alternative.

## Automatic rejection (never allow these)
- Any invented, estimated, rounded-up or unmeasured number in the README, case study, eval report, resume line or demo
- No eval set
- Runs only on localhost
- The developer can't explain their own code
- "Forward Deployed Engineer" used as a job title (it's "FDE-style", listed under Projects)
- Real personal, financial or health data committed to the repo (prescriptions, phone numbers, names, screenshots, recordings)

## The 10 mandatory requirements (all needed, or it's a regular project)
1. **Discovery:** notes from 2 or more sessions, a written problem statement, one success metric agreed with the user **before building**
2. **Messy real data:** 50+ real (anonymised) or realistic examples with real-world problems; cleaning steps documented in the repo
3. **Integration:** reads from or writes to a system the user already uses (Telegram Bot API; WhatsApp was blocked by Meta, see SCOPE section 4), with auth (key in a secrets store), retries and error handling
4. **AI component:** LLM extraction returning structured output (JSON schema)
5. **Evals:** a labelled test set of 50+ cases, a script that scores it, results recorded for 2 or more versions
6. **Guardrails:** human approval before any external action, low-confidence results flagged, personal data masked in logs
7. **Deployment:** public cloud URL, user login, Docker, CI that runs tests on every push
8. **Observability:** every LLM call logged with latency, tokens and cost; an error count that can be shown
9. **Iteration:** at least one logged feedback loop: user feedback, the change made, the eval or metric before and after
10. **Measured impact and handover:** before and after on the agreed metric, measured with the user; README, runbook, architecture diagram, known limitations

## Gates (2-week plan in SCOPE.md section 12; order can't be skipped)
1. Discover: scorecard 12 or more out of 16 (**no product code before this**)
2. Data and evals: baseline score saved
3. First slice: demo to the user
4. Harden and deploy: the user tries it live
5. Iterate: metric moved, logged
6. Hand over: mock interview passed

## Submission pack (8 items, plus the customer message)
Public GitHub repo with a **real commit history** (no bulk upload) and a README that runs it locally in under 10 minutes · live URL plus demo login · 2-minute demo video · one-page case study · discovery notes (names removed) · eval report (size, metric, scores per version) · architecture diagram · runbook and known limitations · message from the proxy customer (or a note that a mentor played the customer).

## Rubric weights (out of 100; 70 = interview-ready)
AI quality and evals 20 · Discovery 15 · Iteration and impact 15 · Data handling 10 · Integration 10 · Guardrails 10 · Deployment and observability 10 · Communication 10

## How to work in this repo
- **Keep code explainable.** The developer must be able to explain every line, including AI-written code. Prefer plain, readable code over clever code. After writing code, explain what it does and why.
- **Every module ships with tests, in the same change** (user rule, 16 Dec 2026). This covers backend services, models, the worker, the eval runner, migrations and frontend components. A module isn't done until it has a test file and CI runs it. LLM calls are always mocked in tests (no API cost in CI); the real model is measured only by the eval, run by hand. Tests that touch the database roll back, so they leave no rows behind.
- **Git: Claude runs `git commit` and `git push` only when Kritarth asks for it in a message**, under Kritarth's name, and never runs anything else that writes history or the remote. Without that message, Claude may prepare files, suggest commit messages and commands (see [docs/COMMITS.md](docs/COMMITS.md)), and run read-only git commands (`status`, `diff`, `log`). Aim for small, real commits as work progresses, never one bulk commit.
- **Synthetic data only** in `evals/`, seeds, tests and the demo account. Real samples stay outside the repo (`Desktop/carebridge-private/`). Keep uploads, dumps and `.env` in `.gitignore`.
- **Mask personal data in logs** (phone numbers, names). Never log message bodies at INFO, and never store prompts in `llm_calls`.
- **The AI never decides alerts.** `EscalationEngine` is rules only. The keyword safety net runs before the LLM.
- **Nothing extracted by AI reaches the parent** until the earner approves it.
- **Numbers come from logs and eval runs only.** If something wasn't measured, leave it out.
- Don't add techniques just to tick boxes (for example RAG). Every AI part must answer "why does this need AI?"
- Interview questions to keep answerable: why AI and what rules would miss, eval results, what happens when the model is wrong, what broke and what changed, integration auth, rate limits and retries, cost and latency per request.

## Fixed decisions (see SCOPE.md)
- Earner uses a **React (Vite) web app**. No Flutter, no FCM. Messages to the parent and alerts to the earner go on **Telegram** (user decision, 16 Dec 2026, after Meta blocked the WhatsApp test number pending business verification).
- **For now, Telegram is off and hidden everywhere in the app** (user decision, 22 Dec 2026): reminders, replies and alerts all go through the app's own chat (SCOPE S19). One setting switches it, `MESSAGING_BACKEND` (`chat` or `telegram`); the Telegram code and tests stay. **Requirement 3 isn't met while it's off**, so before submission Telegram comes back or another system the user already uses takes its place.
- Backend: **FastAPI + PostgreSQL**, an API service and a worker service (APScheduler, every minute)
- **Everything runs in Docker** (user decision, 16 Dec 2026): api, worker, Postgres, the React dev server, tests, migrations and eval runs all go through `docker compose`. Nothing needs Python or Node installed on the host. Production uses the same Dockerfile on Railway.
- Hosting: **Railway** (api, worker, Postgres), **Cloudflare R2** for files, Firebase phone-OTP auth. No AWS.
- LLM: **Claude Haiku 5.5 (`claude-haiku-5-5`) only**, structured outputs. Budget **$5 total**, so CI mocks the LLM and full evals are run by hand.
- Customer: **simulated** (user decision, 16 Dec 2026, replacing "own family"). Discovery is a simulated customer engagement from a fictional persona brief ([docs/discovery/simulated-customer-brief.md](docs/discovery/simulated-customer-brief.md)). Always label it "simulated" (case study, resume, demo); never present persona statements as measurements or claim real users. Live tests are a simulated pilot with the synthetic demo family.
- Timeline: **2 weeks**. Out of scope: Exotel, voice notes (stretch), records vault, visit brief, spend forecast.
- **Version 2 scope** (user decision, 19 Dec 2026): three logins (earner = family owner, caregiver, parent), a chat assistant on Haiku 5.5 for the parent and the earner (read-only tools over the family's own records, layered guardrails, a red-team eval), caregiver uploads, lab reports with earner approval (a narrow F11), medicine stock with days left, charts, and an SOS alarm that repeats until acknowledged. Only the earner approves anything the AI read. Plan and cut order: SCOPE.md section 12.
