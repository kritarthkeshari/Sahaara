# Guideline compliance tracker

Status of every item the FDE-style guidelines check. Update it whenever something moves. **Evidence** must link to a real file, run or log in this repo, not a plan.

Status key: ⬜ not started · 🟡 in progress · ✅ done (with evidence)

_Last updated: 16 Dec 2026_

## Gates
| # | Gate | Status | Evidence |
|---|---|---|---|
| 1 | Scorecard 12 or more out of 16 (no product code before this) | ⬜ | [discovery/scorecard.md](discovery/scorecard.md) |
| 2 | Baseline eval score saved | ✅ Both baselines saved: intent v1 (keyword rules) and prescriptions v1 (Haiku vision, plain prompt). Gate 1 (discovery scorecard) is still open; see open risks. | [evals/REPORT.md](../evals/REPORT.md) |
| 3 | Demo to the user | ⬜ | `discovery/session-3.md` |
| 4 | User tries it live | ⬜ | `discovery/session-4.md` |
| 5 | Metric moved, logged | ⬜ | `docs/feedback-log.md` |
| 6 | Mock interview passed | ⬜ | recording link |

## The 10 mandatory requirements
| # | Requirement | Status | Evidence |
|---|---|---|---|
| 1 | Discovery: 2+ sessions, problem statement, agreed metric before building | 🟡 Kit, desk research and hypotheses ready. **No sessions with a real person yet** (needed to count). | [discovery/](discovery/README.md), [desk-research.md](discovery/desk-research.md), [hypotheses.md](discovery/hypotheses.md) |
| 2 | 50+ messy examples, cleaning documented | 🟡 E2: 121 synthetic replies. E1: 60 synthetic prescription images (155 medicines; handwriting-style, phone photos, Hindi, SOS, crossed-out, bills) from a seeded generator, with data cards. Real (anonymised) samples from the pilot still to add. | [intent data card](../evals/datasets/intent/README.md), [rx data card](../evals/datasets/rx/README.md) |
| 3 | Integration with auth, retries, error handling | 🟡 The sending side is ready: an outbox (`outbound_messages`) retries a failed send on later ticks and marks it `failed` after 3 tries; a `MessagingGateway` interface with a dry-run gateway (records sends, contacts nobody). **The WhatsApp Cloud API client, its auth and the webhook are not built yet.** | [reminders.py](../backend/app/services/reminders.py), [messaging.py](../backend/app/services/messaging.py), [test_reminders.py](../backend/tests/test_reminders.py) |
| 4 | AI with structured JSON output | 🟡 Intent v2 built and evaluated: Haiku 5.5, Pydantic schema via `messages.parse`, safety net first. Prescription extraction v1 built and evaluated (vision, Pydantic schema, confidence per medicine). | [intent_parser.py](../backend/app/services/intent_parser.py), [rx_extraction.py](../backend/app/services/rx_extraction.py), [llm_client.py](../backend/app/services/llm_client.py) |
| 5 | Evals: 50+ labelled, scoring script, 2+ versions | 🟡 Intent (E2): v1 and v2 recorded (accuracy 0.843 → 0.934, help recall 0.88 → 1.00). Prescriptions (E1): v1 recorded (recall 1.000, 0 critical errors, dose accuracy 0.703); v2 next. | [evals/run.py](../evals/run.py), [REPORT.md](../evals/REPORT.md), [FINDINGS.md](../evals/FINDINGS.md) |
| 6 | Guardrails: approval, low-confidence flags, PII masked in logs | 🟡 PII-masking log filter done and tested. Intent confidence below 0.70 becomes `unknown` (forwarded to the earner); an LLM failure also fails safe to `unknown`. **Prescription approval built:** nothing becomes a medicine or reminder until the family owner approves the (edited) list; medicines below 0.70 confidence are highlighted on the review screen; the server refuses unworkable schedules (daily with no time, SOS with a reminder, weekly with no day); helpers can view but not approve. Consent: no dose events or messages for a parent until consent is granted, and a queued message is dropped if consent is withdrawn. Missed-dose alerts come from rules in the worker (no AI). | [prescription_flow.py](../backend/app/services/prescription_flow.py), [schemas.py](../backend/app/schemas.py), [test_prescriptions_api.py](../backend/tests/test_prescriptions_api.py), [ReviewScreen.tsx](../frontend/src/components/ReviewScreen.tsx), [intent_parser.py](../backend/app/services/intent_parser.py) |
| 7 | Public URL, login, Docker, CI on every push | 🟡 Docker (dev and production image) done. CI runs lint, 169 backend tests (incl. migrations vs models, the API end to end, and a replayed reminder day) and 35 frontend tests on every push. Login is a dev-only stand-in (`X-Dev-User`, refused when `APP_ENV=production`); Firebase OTP and deploy not done yet. | `Dockerfile`, `docker-compose.yml`, `.github/workflows/ci.yml` |
| 8 | LLM calls logged (latency, tokens, cost), error count | 🟡 `llm_calls` table and migration done; every call recorded with latency, tokens, cost and status (no prompt text stored). The `/ops/metrics` view for the error count isn't built yet. | [llm_call.py](../backend/app/models/llm_call.py), [llm_client.py](../backend/app/services/llm_client.py) |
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
| Message from the proxy customer (or mentor note) | ⬜ |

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
| ~~No real customer yet~~ | Resolved: own family (Kritarth as earner, his parent as user). Self-as-customer bias is mitigated per [own-family-guide.md](discovery/own-family-guide.md). |
| Mentor OK on real medicine data in the pilot | Open |
| **Code started before gate 1** (16 Dec, at the developer's decision). The scaffold has no product features. | Open. Commit the session notes and scorecard before any feature code, and say so honestly if asked. |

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
