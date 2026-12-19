# Guideline compliance tracker

Status of every item the FDE-style guidelines check. Update it whenever something moves. **Evidence** must link to a real file, run or log in this repo, not a plan.

Status key: ⬜ not started · 🟡 in progress · ✅ done (with evidence)

_Last updated: 16 Dec 2026_

## Gates
| # | Gate | Status | Evidence |
|---|---|---|---|
| 1 | Scorecard 12 or more out of 16 (no product code before this) | ✅ 12/16 with a **simulated customer** (real user 0, existing system 1, timeline 1 after the v2 scope on 19 Dec; it was 13/16 on 16 Dec). Passed after code had started (see open risks). | [discovery/scorecard.md](discovery/scorecard.md) |
| 2 | Baseline eval score saved | ✅ Both baselines saved: intent v1 (keyword rules) and prescriptions v1 (Haiku vision, plain prompt). Gate 1 (discovery scorecard) is still open; see open risks. | [evals/REPORT.md](../evals/REPORT.md) |
| 3 | Demo to the user | ⬜ | `discovery/session-3.md` |
| 4 | User tries it live | ⬜ | `discovery/session-4.md` |
| 5 | Metric moved, logged | ⬜ | `docs/feedback-log.md` |
| 6 | Mock interview passed | ⬜ | recording link |

## The 10 mandatory requirements
| # | Requirement | Status | Evidence |
|---|---|---|---|
| 1 | Discovery: 2+ sessions, problem statement, agreed metric before building | 🟡 Two **simulated** sessions written from a fictional persona brief, a problem statement and an agreed metric (minutes from a missed dose to the earner knowing; share of doses known by 21:00). No real person or mentor took part: the guidelines' fallback expects a mentor to play the customer, so this is weaker than either, and it came after code started. Always labelled simulated. | [simulated-customer-brief.md](discovery/simulated-customer-brief.md), [session-1.md](discovery/session-1.md), [session-2.md](discovery/session-2.md), [scorecard.md](discovery/scorecard.md) |
| 2 | 50+ messy examples, cleaning documented | 🟡 E2: 121 synthetic replies. E1: 60 synthetic prescription images (155 medicines; handwriting-style, phone photos, Hindi, SOS, crossed-out, bills) from a seeded generator, with data cards. Real (anonymised) samples from the pilot still to add. | [intent data card](../evals/datasets/intent/README.md), [rx data card](../evals/datasets/rx/README.md) |
| 3 | Integration with auth, retries, error handling | 🟡 **Telegram Bot API** (WhatsApp blocked by Meta pending business verification, error 131031; decision in SCOPE section 4). Built: `TelegramGateway` (bot token from the secrets store, never logged; retries 429 using Telegram's `retry_after`, 5xx and network errors with backoff, 3 tries; 400/403 fail at once), an outbox (`outbound_messages`) that retries on later ticks and marks `failed` after 3 attempts, a webhook checked by a secret header, one-time Start links, and a local long-polling runner. Telegram is mocked in tests. **Tried live on 16 Dec 2026** with the developer's own chat as the demo parent and owner: Start link, consent button, a worker-sent reminder, and the "taken" button marking both doses and sending the ack. Still open: the parent has to confirm they use Telegram ("already uses"), and the webhook path needs the deployed URL. | [messaging.py](../backend/app/services/messaging.py), [outbox.py](../backend/app/services/outbox.py), [replies.py](../backend/app/services/replies.py), [telegram.py](../backend/app/api/telegram.py), [test_messaging.py](../backend/tests/test_messaging.py), [test_replies.py](../backend/tests/test_replies.py) |
| 4 | AI with structured JSON output | 🟡 Intent v2 built and evaluated: Haiku 5.5, Pydantic schema via `messages.parse`, safety net first. Prescription extraction v1 built and evaluated (vision, Pydantic schema, confidence per medicine). | [intent_parser.py](../backend/app/services/intent_parser.py), [rx_extraction.py](../backend/app/services/rx_extraction.py), [llm_client.py](../backend/app/services/llm_client.py) |
| 5 | Evals: 50+ labelled, scoring script, 2+ versions | 🟡 Intent (E2): v1 and v2 recorded (accuracy 0.843 → 0.934, help recall 0.88 → 1.00). Prescriptions (E1): v1 recorded (recall 1.000, 0 critical errors, dose accuracy 0.703); v2 next. | [evals/run.py](../evals/run.py), [REPORT.md](../evals/REPORT.md), [FINDINGS.md](../evals/FINDINGS.md) |
| 6 | Guardrails: approval, low-confidence flags, PII masked in logs | 🟡 PII-masking log filter done and tested. Intent confidence below 0.70 becomes `unknown` (forwarded to the earner); an LLM failure also fails safe to `unknown`. **Prescription approval built:** nothing becomes a medicine or reminder until the family owner approves the (edited) list; medicines below 0.70 confidence are highlighted on the review screen; the server refuses unworkable schedules (daily with no time, SOS with a reminder, weekly with no day); helpers can view but not approve. Consent: no dose events or messages for a parent until consent is granted, and a queued message is dropped if consent is withdrawn. Consent is asked with buttons after the parent taps Start; "STOP" withdraws it; no model call is made for a parent who hasn't consented. Missed-dose alerts come from rules in the worker (no AI). An emergency word in a reply raises an SOS to every family member before any model call; low-confidence replies are not acted on, only forwarded to the owner. Reply text is not stored in `inbound_messages` and not logged. | [prescription_flow.py](../backend/app/services/prescription_flow.py), [schemas.py](../backend/app/schemas.py), [test_prescriptions_api.py](../backend/tests/test_prescriptions_api.py), [ReviewScreen.tsx](../frontend/src/components/ReviewScreen.tsx), [intent_parser.py](../backend/app/services/intent_parser.py) |
| 7 | Public URL, login, Docker, CI on every push | 🟡 Docker (dev and production image) done. CI runs lint, 236 backend tests (incl. migrations vs models, the API end to end, and a replayed reminder day) and 51 frontend tests on every push. Login is a dev-only stand-in (`X-Dev-User`, refused when `APP_ENV=production`); Firebase OTP and deploy not done yet. | `Dockerfile`, `docker-compose.yml`, `.github/workflows/ci.yml` |
| 8 | LLM calls logged (latency, tokens, cost), error count | 🟡 `llm_calls` records every call with latency, tokens, cost and status (no prompt text stored). **Ops page built** (`GET /api/v1/ops/metrics`, owner only, and the dashboard's Ops tab): call count, average/p50/p95 latency, tokens, total cost, AI calls by purpose and result, failed AI calls and failed Telegram sends. Shown locally; needs the deploy to be public. | [llm_call.py](../backend/app/models/llm_call.py), [activity.py](../backend/app/api/activity.py), [OpsPage.tsx](../frontend/src/components/OpsPage.tsx), [test_activity_api.py](../backend/tests/test_activity_api.py) |
| 9 | One logged feedback loop with before and after | ⬜ | `docs/feedback-log.md` |
| 10 | Before and after on the metric; README, runbook, diagram, limitations | ⬜ | `docs/case-study.md`, `README.md`, `docs/runbook.md` |

## Submission pack
| Item | Status |
|---|---|
| Public repo with a real commit history and a README that runs locally in under 10 minutes | ⬜ |
| Live URL plus demo login | ⬜ |
| 2-minute demo video | ⬜ |
| One-page case study | ⬜ |
| Discovery notes from every session, names removed | ⬜ |
| Eval report: size, metric, scores per version | ⬜ |
| Architecture diagram | ⬜ |
| Runbook and known limitations | ⬜ |
| Message from the proxy customer (or a note that the customer was simulated) | ⬜ Simulated customer: a note in the case study instead of a message |

## Automatic rejection checks (re-check before submitting)
| Check | OK? |
|---|---|
| No invented or unmeasured number anywhere | ⬜ |
| Eval set exists | ⬜ |
| Runs on a public URL, not just localhost | ⬜ |
| I can explain every file (reviewer picks any) | ⬜ |
| "FDE-style" in the title, never "Forward Deployed Engineer" as a job title | ⬜ |
| No real personal or health data in the repo, including git history | ⬜ |

## Open risks
| Risk | Status |
|---|---|
| **Clone risk:** TextMyPill already does WhatsApp reminders plus prescription-to-schedule with confirmation ([desk-research.md](discovery/desk-research.md), section 4) | Open. Needs differentiation from discovery, and prior work cited in the case study. |
| **Simulated customer** (16 Dec 2026, replacing own family) | Open by nature: discovery is weaker than with a real user (real user 0/2), the "before" on the metric is a persona statement, not a measurement, and the impact numbers will come from a simulated pilot. Label it everywhere; a mentor reading or playing the brief would strengthen it. |
| Mentor OK on real medicine data in the pilot | Open |
| **Code started before gate 1** (16 Dec, at the developer's decision). The scaffold has no product features. | Open. Commit the session notes and scorecard before any feature code, and say so honestly if asked. |
| **Existing system:** the integration is Telegram, which the parent may not already use (WhatsApp was blocked by Meta). | Open. Ask the parent in discovery and record it; if they install Telegram for the pilot, say so in the case study and score "existing system" 1, not 2. |

## Mock interview: 12 questions (prepare answers as the project goes)
| # | Question | Ready? |
|---|---|---|
| 1 | Who was your user, and how did you find the problem? | ⬜ |
| 2 | Show me the raw data. What was wrong with it? | ⬜ |
| 3 | Why does this need AI? What would a rule-based version miss? | 🟡 [FINDINGS.md](../evals/FINDINGS.md): rules missed 3 of 25 emergencies; v2 caught all 3 |
| 4 | How do you know it works? Show the eval results. | 🟡 Intent v1 vs v2 and prescriptions v1 in [REPORT.md](../evals/REPORT.md) |
| 5 | What happens when the model is wrong? | 🟡 [FINDINGS.md](../evals/FINDINGS.md): the prescription errors are blanks the earner must fill in, and a crossed-out line came back at confidence 0.4 (flagged). Intent errors become `unknown` and go to the earner. |
| 6 | What broke when the user tried it, and what did you change? | ⬜ |
| 7 | Walk me through the integration: auth, rate limits, failures, retries | ⬜ |
| 8 | What does one request cost, and how long does it take? | 🟡 Intent: about $0.0001 per LLM call, p50 793 ms (eval run, 16 Dec). Production figures still to come. |
| 9 | Your user asks for a feature outside scope. What do you say? | ⬜ |
| 10 | What would you build next with three more months? | ⬜ |
| 11 | Explain this function (reviewer picks any file) | ⬜ |
| 12 | New case: scope a vague customer problem out loud in 10 minutes | ⬜ |

## Resume line (fill only from measured results)
> [Project name] (FDE-style, built for [user or "simulated customer engagement"]): Ran discovery with [who] to scope [workflow]. Built [AI approach] on [data type], integrated with [system] via [auth]. [N]-case eval set at [X]% [metric]. Human approval step; deployed on [cloud] with logging and CI. Cut [task] from [A] to [B].
