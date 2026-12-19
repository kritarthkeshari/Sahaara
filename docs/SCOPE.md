# CareBridge MVP: 2-week FDE-style scope (v4)

> **Hosting: Railway** (chosen 16 Dec 2026). AWS is not used.

> **Version 2 scope (19 Dec 2026, developer's decision after mentor advice on guardrails).** Three logins (earner, caregiver, parent), a chat assistant on Claude Haiku 5.5 for the parent and the earner, caregiver uploads of prescriptions and lab reports, medicine stock with days left, charts, and an SOS alarm that repeats until someone acknowledges it. The tested core stays: reminders, Telegram, reply understanding, prescription reading and their evals. This is a **scope decision, not a discovery finding**: the simulated sessions didn't cover these roles. New rows are S10–S14 in section 3; the replan is in section 12.

Date: 15 Dec 2026 · Author: Kritarth Keshari
Replaces the scope in *CareBridge — System Design (Assignment 01)* (7 Nov 2026). The design's principles stay the same: a modular monolith, rules decide alerts, AI only interprets. What changes is **the size of the scope**, plus what the FDE program guidelines require.

> **Rule from the guidelines:** no product code in week 1. Week 1 is discovery, data and the baseline eval. Code starts only after the problem scores 12 or more out of 16.

---

## 1. Problem and user

**Problem.** An earning child who lives in another city can't tell whether their parent took their medicines. So they call several times a day, and they still find out about a missed dose late or not at all.

**Customer: simulated (decided 16 Dec 2026).** Discovery is a **simulated customer engagement**: a fictional earner and parent ([brief](discovery/simulated-customer-brief.md)) answer both sessions in character ([session 1](discovery/session-1.md), [session 2](discovery/session-2.md)). They were written by the developer with an AI assistant; no real person or mentor took part. This replaces the earlier "own family" plan. Everywhere it's described (case study, resume, demo) it's called "simulated customer engagement", and no persona statement is reported as a measurement.

| | |
|---|---|
| Earner (E1, fictional) | 34, full-time QA lead in a metro city, only child, a day's train ride from the parent |
| Parent (P1, fictional) | Father, 71, widowed, lives alone in a small town; 4 daily medicines (morning, night) plus one "as needed"; uses WhatsApp daily, not Telegram; Hindi first |
| Helper (H1, fictional) | Neighbour; emergencies only |

**Problem statement (from simulated session 2):** "I live far from my father, who lives alone. I call him twice a day just to ask whether he took his medicines, and I still find out about a missed dose or an empty strip hours or days late. He finds being asked every day tiring."

**Success metric (agreed with the simulated customer in session 2):**
- **Primary:** minutes from a missed dose to the earner knowing, from system logs (dose time to the missed-dose alert). The "before" is a persona statement ("the night call or later"), **not a measured baseline**, and is reported that way.
- **Secondary (from system logs):** the share of each day's doses whose status is known by 21:00.
- Dropped: check-in calls per day. It needs a real earner's call log, and there is none.
- "After" numbers come from a **simulated pilot**: the developer plays the earner and parent on Telegram with the synthetic demo family.

Only measured numbers go in the report. If a measurement didn't happen, it's left out.

---

## 2. Scorecard target (needs 12 or more out of 16)

| Criterion | Target | How this scope earns it |
|---|---|---|
| Real user | 0 (simulated) | Simulated customer; scored 0 in [scorecard.md](discovery/scorecard.md) |
| Frequency | 2 | Doses happen every day |
| Messy data | 2 | Prescription photos (handwriting, blur, abbreviations such as BD/TDS/1-0-1) plus Hinglish replies |
| Existing system | 1 | Telegram Bot API. WhatsApp was the first choice but Meta blocked it (section 4, 16 Dec 2026). The simulated parent uses WhatsApp, not Telegram. |
| Clear metric | 2 | Check-in calls per day, measured before and after |
| AI is necessary | 2 | Reading prescriptions can't be done with rules. Free-text Hinglish replies also need AI. |
| Risk to manage | 2 | A wrong schedule or a missed SOS has a real cost, so the earner approves each schedule |
| Fits 3 weeks | 2 | One workflow and one user group, after the cuts in section 4 |

Score it honestly after session 1. If something gets a 0, fix the scope before writing code.

---

## 3. In scope

| ID | Feature | Notes |
|---|---|---|
| S1 | **Sign-in and care circle** | The earner signs in on the web app with Firebase phone OTP, creates a family and adds helpers (alerts only). Reviewers get a demo login through Firebase test phone numbers. |
| S2 | **Parent profile and consent** | Language, emergency card fields. The earner sends the parent a one-time Telegram Start link; once they tap Start, the bot asks for consent (हाँ / नहीं buttons), and nothing else is sent until they say yes. "STOP" turns it off. |
| S3 | **Prescription to schedule (AI), with approval** | The earner uploads a photo or PDF. Claude extracts the medicines as JSON. The earner reviews it (low-confidence fields are highlighted), edits and **approves** it. Only then are medicines and schedules created. |
| S4 | Manual medicine add and edit | Fallback when extraction fails, and for corrections |
| S5 | **Telegram reminders** | A message with "ले ली" / "अभी नहीं" buttons at each dose time, plus one follow-up after 60 minutes |
| S6 | **Reply understanding (AI)** | Button taps map straight to an intent. Free text first passes the keyword safety net, then the LLM classifies it as `{intent, confidence}`. Below 0.70 confidence it becomes `unknown` and goes to the earner. |
| S7 | **Escalation (rules only)** | No reply after the follow-up: the dose is `unconfirmed` and the earner gets a missed-dose alert. "Help" or an emergency word: an SOS goes to the earner and helpers with the emergency card. `unknown`: the reply is forwarded to the earner. All alerts go **on Telegram** to family members who connected it, and also appear on the dashboard. |
| S8 | **Earner web dashboard** | Today's doses and their status, alerts with an acknowledge button, prescriptions waiting for review, medicines, family settings |
| S9 | **Ops page** (for the reviewer) | LLM calls, average latency, tokens, cost, error counts, failed Telegram sends |
| S10 | **Three logins** (v2, phase 1) | Earner (family owner: approves, manages, sees everything), caregiver (lives near the parent: uploads, records refills, marks "I gave it", never approves), parent (today's medicines, "I took it", a help button). The earner invites caregivers and parents by phone number; logging in with that number links the account. |
| S11 | **Medicine stock** (v2, phase 1) | Refills and counts are recorded by the caregiver or earner; each dose marked taken subtracts its tablets. Days left per medicine, and a rule-based low-stock alert (3 days or less) to the earner and caregivers. Replaces the "refill alerts" stretch goal. |
| S12 | **SOS alarm** (v2, phase 1) | The dashboard rings and shows a full-screen alarm with call buttons; the Telegram SOS repeats every 2 minutes until a person taps "I've seen it" (at most 15 times). Acknowledging records "on it" or "false alarm" and tells everyone else and the parent. |
| S13 | **Chat assistant** (v2, phase 2) | Claude Haiku 5.5 answers the earner and the parent from the family's own records through read-only tools. Guardrails and a red-team eval: section 9 and section 8. |
| S14 | **Lab reports** (v2, phase 3) | The caregiver uploads a lab report; Claude reads the values; the earner approves them before they appear in charts. Other documents can be uploaded and listed, but the AI doesn't read them. |

**Stretch goals, only if there's spare time:** an evening digest message, voice notes through Sarvam speech-to-text, the chat assistant inside Telegram.

## 4. Out of scope (cut from the original design)

| Cut | Why |
|---|---|
| Flutter app | The earner uses the browser. A live URL is easier for reviewers to use. |
| FCM push | Replaced by Telegram alerts to the earner |
| WhatsApp Cloud API | **Blocked, replaced by Telegram (16 Dec 2026).** The test number's sends failed with error 131031 ("Business Account locked"); Meta requires business verification with registration documents, which a student project doesn't have. The `MessagingGateway` interface kept the change to one new class. |
| Exotel voice calls and SMS fallback | A second messaging provider doesn't fit in 3 weeks. Known limitation. |
| F10 records vault, F12 visit brief, F13 spend forecast | Each is a project of its own. Listed as next steps. **F11 lab timeline** came back in a narrow form in v2 (S14: approved lab values and their charts only). |
| Sibling/viewer role | Not needed for one earner and one parent. (v2 adds a **caregiver** role instead, S10: it acts, it doesn't only view.) |
| Voice notes (F5 voice part) | Stretch only. Text and buttons come first. |

---

## 5. Architecture (changes from the design doc)

```
Browser (React + Vite, Firebase JS SDK)
      │ HTTPS (Bearer Firebase ID token)
      ▼
Railway edge (TLS on *.up.railway.app)
      ▼
CareBridge API (FastAPI, also serves the React build)  ◄── Telegram webhook (secret-token header checked)
      │                         ▲
      ├── PostgreSQL 16 (Railway Postgres service)
      ├── Cloudflare R2 (private bucket, S3-compatible; prescriptions via pre-signed URLs)
      ├── Claude API (extraction + intent, JSON schema output)
      └── Worker (same codebase, APScheduler, every minute) ──► Telegram Bot API

Local development: `docker compose --profile telegram up bot` long-polls Telegram
instead of the webhook (no public URL needed); both call the same reply handler.
```

- **Hosting: Railway**, in one project with three services:
  - `api`: built from the repo's `Dockerfile`, runs uvicorn, and also serves the built React app, so everything is on one domain and needs no CORS
  - `worker`: the **same image** with a different start command; it runs APScheduler every minute. It's a long-running service, not a Railway cron job, so it never sleeps.
  - `postgres`: Railway's Postgres service
  - Railway gives a free `*.up.railway.app` domain with valid HTTPS, which Telegram webhooks accept, so **no domain or certificate setup is needed**
  - Region: Southeast Asia (Singapore), the closest to India. Railway has no India region (see known limitations).
  - Deploys: Railway auto-deploys `main` from GitHub, set to wait until the CI checks pass
  - Cost: the trial credit covers development. The Hobby plan (about $5/month) is needed once the trial runs out. Check Railway's current pricing.
- **Rate limiting:** there's no Nginx in front, so rate limiting is done in the app (`slowapi`), mainly on login and the webhooks
- **Files:** **Cloudflare R2**, which has a free tier and an S3-compatible API, so `boto3` pre-signed upload and download URLs work unchanged. The bucket is private.
- **Secrets:** Railway service variables (sealed for API keys) in production, and GitHub Actions secrets for CI. Nothing secret goes in the repo or the images. `.env.example` lists only the variable names, and `.env` is in `.gitignore`.
- **Messaging:** `MessagingGateway` has two implementations: `TelegramGateway` (the Bot API, auth by the bot token) and `DryRunGateway` (tests, no token). Telegram calls retry 429s (waiting the `retry_after` Telegram gives), 5xx and network errors with exponential backoff, 3 tries; 400/403 (for example the parent blocked the bot) fail at once. Every send is recorded in `outbound_messages` first (the outbox); the worker retries temporary failures on later ticks, up to 3 attempts. Replies (acks) and SOS alerts are sent immediately but recorded the same way.
- **Model:** **Claude Haiku 5.5 (`claude-haiku-5-5`) for both AI features**, pinned in config. Structured outputs (`output_config.format`) return JSON that is also checked against a Pydantic schema. If the JSON is invalid, it retries once, then fails safely: extraction is marked `failed` and the intent becomes `unknown`.
  - Prescription extraction: adaptive thinking, effort `medium` (Haiku 5.5's default)
  - Intent classification: effort `low`, `max_tokens` about 256
- **Budget: $5 of Claude credits.** Haiku 5.5 costs $0.10 per million input tokens and $0.50 per million output tokens (for prompts up to 100K tokens). These are rough estimates; replace them with the real figures from `llm_calls` after the first runs.
  - One prescription image: about 3K tokens in and up to 1.5K out (thinking included), so roughly $0.001 a call
  - One intent classification: about 0.5K tokens in and 0.2K out, so roughly $0.0002 a call
  - Evals: 60 prescriptions plus 120 replies, × 2 versions, × about 5 reruns each, comes to under $1
  - The pilot and development testing should cost well under $1 more
  - Set a $5 monthly spend limit in the Claude Console, and keep the full eval runs manual (CI mocks the LLM)
- **Known risk:** Haiku is the smallest model and may misread handwriting. That is acceptable here: the eval measures it honestly, low-confidence fields are flagged, and the earner approves every schedule. Switching to a bigger model is a config change, but it would cost more credits.

## 6. Data model (12 tables)

**Kept, simplified:** `users` (no `fcm_token`), `families` (no budget/EMI fields), `family_members` (roles `owner`, `helper`), `parents`, `medicines` (adds `source ENUM(manual, prescription)`, `prescription_id` FK nullable, `instructions` such as "after food"), `medicine_schedules`, `dose_events`, `inbound_messages`, `alerts`.

**Removed:** `records`, `lab_values`, `appointments`, `expenses`.

**New:**

`prescriptions`

| Field | Type | Notes |
|---|---|---|
| parent_id | UUID | FK → parents.id |
| uploaded_by | UUID | FK → users.id |
| file_key | TEXT | R2 object key, never a public URL |
| mime_type | VARCHAR(50) | |
| status | ENUM(uploaded, extracting, needs_review, approved, rejected, failed) | |
| extracted_json | JSONB | Raw model output (validated) |
| approved_json | JSONB | What the earner approved after edits |
| prompt_version | VARCHAR(20) | e.g. `rx_v2` |
| approved_by / approved_at | UUID / TIMESTAMPTZ | Audit of the human approval |

`llm_calls`

| Field | Type | Notes |
|---|---|---|
| purpose | ENUM(rx_extract, intent_classify) | |
| model / prompt_version | VARCHAR | |
| input_tokens / output_tokens | INTEGER | From the API response |
| latency_ms | INTEGER | |
| cost_usd | NUMERIC(10,6) | Tokens × the published price for the pinned model, stored in config |
| status | ENUM(ok, api_error, invalid_json, timeout) | Feeds the error count |
| related_id | UUID | prescription or inbound message |

Prompts and outputs are **not** stored here. That keeps personal and health text out of logs.

`parents` and `family_members` also get `telegram_chat_id` (where to send) and `telegram_link_token` (one-time code in the Start link, cleared once used).

`inbound_messages`: one row per Telegram update (`provider_update_id` unique, so a repeat is ignored), `parent_id`/`member_id`, `kind` (button, text, command), and what was understood (`intent`, `intent_source`). **The text itself is not stored**; it only goes into an alert when a person needs to read it (SOS, unclear reply).

`outbound_messages`: `parent_id`/`member_id`, `kind` (reminder, follow_up, alert, consent, ack), `template`, `provider_message_id`, `status ENUM(queued, sent, delivered, failed)`, `attempts`, `last_error`.

## 7. API (all under `/api/v1`)

| Method | Path | Feature |
|---|---|---|
| POST | /auth/session | S1 |
| POST | /families · GET /families (the user's families, with parents) | S1 |
| POST | /families/{id}/members | S1 |
| POST | /families/{id}/parents · PATCH /parents/{id} | S2 |
| GET | /parents/{id}/emergency-card | S7 |
| POST | /parents/{id}/prescriptions | S3: multipart photo upload (JPEG/PNG/WebP, max 10 MB); saves it and starts extraction in the background. Pre-signed R2 upload URLs replace this at deploy if uploads get large. |
| GET | /parents/{id}/prescriptions · GET /prescriptions/{id}/file | S3: list, and the photo itself for the review screen (private, no-store) |
| GET | /prescriptions/{id} | S3: status and extracted JSON, for the review screen |
| POST | /prescriptions/{id}/approve | S3: body = the edited medicine list; creates medicines and schedules |
| POST | /prescriptions/{id}/reject | S3 |
| POST · GET | /parents/{id}/medicines · PATCH /medicines/{id} | S4 |
| GET | /parents/{id}/dose-events?day= | S8: one day in the parent's time zone (default: today) |
| GET | /families/{id}/alerts?only_open= · POST /alerts/{id}/acknowledge | S7, S8: any family member can acknowledge; repeating it is harmless |
| POST | /webhooks/telegram | S2, S5, S6: refused (401) without the `X-Telegram-Bot-Api-Secret-Token` header |
| GET | /parents/{id}/telegram-link | S2: the parent's Start link and whether they're connected (owner only) |
| GET | /families/{id}/telegram-link | S7: your own Start link, so alerts reach you |
| GET | /ops/metrics | S9 (owner only): LLM calls, latency avg/p50/p95, tokens, cost, failed AI calls, failed sends |
| GET | /parents/{id}/messages?limit= | S8: the parent's conversation with the bot (our messages as sent; replies as understood, never their text) |

Removed: `/webhooks/voice`, records, lab values, appointments, expenses, spend forecast, digest.

## 8. AI components and evals

### E1: Prescription extraction (S3)
- **Output schema:** `medicines: [{name, strength, form (tablet/capsule/gel/drops/…), units_per_dose, frequency (daily/weekly/as_needed), timings: [HH:MM or morning/afternoon/night], days_of_week, duration_days, instructions, confidence}]`, `unreadable_parts: [..]`
  - **`as_needed` medicines get no reminders.** On a prescription, "SOS" or "PRN" means *take when needed*. They're listed on the dashboard only. The prescription's "SOS" is unrelated to the reply-side emergency SOS.
  - **Weekly medicines** use `days_of_week` with a single day.
- **Dataset (50+ cases, synthetic or anonymised only):** printed and handwritten-style prescriptions, phone photos (blur, tilt, shadows), pharmacy bills, Hindi/English mix, abbreviations (OD, BD, TDS, HS, SOS/PRN, 1-0-1, ½ tab), as-needed and weekly medicines, topical forms (gels), **two patients' prescriptions in one family**, missing fields. Each has a gold JSON label.
- **Metrics:** medicine-level precision and recall (normalised name match), field accuracy for strength, dose, timing and frequency, and the **critical error rate**: a wrong dose or wrong timing that the confidence score didn't flag, **or an as-needed medicine read as a scheduled one**, which would send wrong reminders.
- **Versions:** `rx_v1` is the plain prompt. `rx_v2` adds a stricter schema, abbreviation normalisation and the fixes found during the pilot.

### E2: Reply intent (S6)
- **Dataset (100+ cases):** romanised Hinglish, Devanagari, typos, emoji, one-word replies, sarcasm and ambiguity, emergency phrases ("gir gayi", "chakkar aa raha", "seene mein dard"), refill requests.
- **Labels:** taken, not_yet, refill, help, unknown
- **Metrics:** accuracy, macro F1 and **help recall**, the safety metric: every emergency message must end up as an SOS.
- **Versions:** `v1` is the keyword rules alone, which is the baseline and answers "why AI?". `v2` is the keyword safety net plus the LLM.

### Eval tooling
- `evals/datasets/{rx,intent}/` holds the inputs and labels. `data/README.md` documents how the data was made and cleaned.
- `python -m evals.run --suite intent --version v2` writes `evals/results/<suite>_<version>_<date>.json` and adds a row to `evals/REPORT.md`.
- CI runs the unit tests with a mocked LLM. Full evals run by hand (they cost money), and their results are committed.

## 9. Guardrails

| Guardrail | Where |
|---|---|
| **Human approval before any external action that came from AI** | Nothing extracted from a prescription reaches the parent until the earner approves it (S3) |
| Low-confidence flagging | Extraction fields with confidence below the threshold are highlighted on the review screen. Intents below 0.70 become `unknown` and go to the earner. |
| AI never decides alerts | `EscalationEngine` is rules only. The keyword safety net runs **before** the LLM, so an emergency word becomes an SOS even if the LLM fails. |
| SOS is not held for approval | By design: it's rule-triggered, and delaying it is the bigger risk. This is explained in the case study. |
| Personal data masked in logs | A logging filter masks phone numbers (`+91******3210`) and names. Message bodies are never logged at INFO. `llm_calls` stores no prompt text. |
| Consent | No message except the consent request goes out until `consent_status = granted`, and the parent can revoke it ("STOP") |
| Webhook security | The secret-token header set with `setWebhook` (compared in constant time), plus the unique `provider_update_id` so repeats are ignored. Start links are one-time, so a forwarded link can't take over a chat later. |
| No real health data in the repo | Seed data, eval sets and the demo account are synthetic. `.gitignore` covers uploads and dumps. |

## 10. Deployment, CI, observability

- **Live URL:** `https://<app>.up.railway.app` serves the React app and the API over HTTPS, with a demo login.
- **Everything in Docker:** development, tests, migrations and eval runs all run through `docker compose` (for example `docker compose run --rm api pytest`), so the host only needs Docker Desktop and git.
- **Docker:** one `Dockerfile` (a multi-stage build: the React build, then the Python app), which Railway builds for both `api` and `worker`. `docker-compose.yml` runs api, worker and Postgres locally, so the README setup takes under 10 minutes.
- **CI (GitHub Actions, every push):** ruff, pytest (API and rules, LLM mocked), the frontend build, and a Docker build. Railway deploys only after CI passes.
- **Observability:** structured JSON logs, the `llm_calls` and `outbound_messages` tables, and `/ops/metrics` with counts, p50/p95 latency, total cost and error counts by type

## 11. Mapping to the 10 mandatory requirements

| # | Requirement | Covered by |
|---|---|---|
| 1 | Discovery | `docs/discovery/session-1.md`, `session-2.md`, problem statement and agreed metric in section 1 |
| 2 | Messy data, 50+ | E1 (50+) and E2 (100+) datasets; `data/README.md` |
| 3 | Integration | Telegram Bot API: bot token in Railway sealed variables, secret-checked webhook, retries and backoff (429/5xx), the `outbound_messages` outbox |
| 4 | AI structured output | E1 and E2 with JSON schemas, validated by Pydantic |
| 5 | Evals | `evals/` and `REPORT.md` with v1 and v2 for both suites |
| 6 | Guardrails | Section 9 |
| 7 | Deployment | Railway (Dockerfile build, HTTPS URL), Firebase login, GitHub Actions |
| 8 | Observability | `llm_calls`, `/ops/metrics`, error counts |
| 9 | Iteration | `docs/feedback-log.md`: feedback, change, eval or metric before and after |
| 10 | Impact and handover | Before and after on the check-in-calls metric; README, `docs/runbook.md`, architecture diagram, known limitations |

---

## 12. Two-week plan (the program's six gates, compressed)

Finishing in 2 weeks is fine as long as every gate is passed in order. Doing it means **no stretch goals** and starting the "before" measurement on day 2.

### Week 1
**Days 1–2, Discover (no product code)**
- Find the proxy customer, or set up the mentor brief
- Session 1 on day 1: watch how they check on medicines today. Write the notes the same evening.
- Session 2 on day 2: confirm the workflow, **agree the metric**, and start the earner's "before" call log (it runs until the pilot starts)
- Score the problem. **Gate: 12 or more out of 16.**
- Setup on day 1 (not code): a Telegram bot from @BotFather (WhatsApp was tried first and blocked, see section 4). Firebase project. Railway account (connect GitHub). Cloudflare R2 bucket.

**Days 3–4, Data and evals**
- Build the E1 dataset (50+ prescriptions) and the E2 dataset (100+ replies), label them, write the eval runner
- Run the baselines: intent `v1` (keyword rules) and `rx_v1`. **Gate: baseline scores saved in `evals/REPORT.md`.**

**Days 5–7, First slice**
- FastAPI skeleton, migrations, Firebase auth, family and parent endpoints
- Prescription upload → extraction → review screen → approve → medicines and schedules created
- Worker sends the Telegram reminder, the parent taps a button, the dose is updated, and it shows on the dashboard
- **Gate: demo to the user (day 7).**

### Week 2
**Days 8–9, Harden and deploy**
- Free-text intent (LLM), keyword safety net, follow-up, missed-dose and SOS alerts on Telegram
- PII-masking logger, `llm_calls`, `/ops/metrics`, retries
- Deploy with Docker, TLS, CI, demo login
- **Gate: the user tries it live (day 9).** The pilot and the "after" measurement start.

**Days 10–12, Iterate**
- Collect feedback, fix the top issues, log them in `feedback-log.md`
- Build `rx_v2`, run intent `v2` and compare against the baselines. **Gate: metric moved, logged.**

**Days 13–14, Hand over**
- Close the "after" log with the user and compare it with the "before" log
- README (runs locally in under 10 minutes), runbook, architecture diagram, known limitations
- One-page case study, 2-minute demo video, a message from the customer
- Recorded mock interview with all 12 questions. **Gate: passed.**

> The pilot is very short: about 4–5 days of real use (days 9–13), against a "before" log of about 7 days. Report exactly that and don't extrapolate.
>
> If you fall behind, cut in this order: the `/ops/metrics` page (show the `llm_calls` table instead), then free-text intent in the live app (keep buttons only, but still run the E2 eval). Never cut evals, approval or deployment.

### Version 2 replan (19 Dec 2026, day 4)

The v2 scope (S10–S14) replaces the rest of the plan above. About 10 days were left on 19 Dec.

| Phase | Days | What it adds | What shows at the end |
|---|---|---|---|
| 1 | 3 | Three logins, stock and days left, caregiver uploads, "I gave it", the SOS alarm (dashboard alarm, Telegram repeats with an "I've seen it" button, the parent's help button), adherence and stock charts | The whole flow across all three logins, on synthetic demo data |
| 2 | 2.5 | The chat assistant and its guardrails. The eval sets (chat answers, guardrail red team) are written before the prompt | Earner and parent chat; guardrail scores for v1 (prompt only) and v2 (code guardrails) |
| 3 | 2 | Lab reports: upload, Claude reads the values, the earner approves, trend charts; the lab-report eval | Upload a report, approve it, see the trend |
| 4 | 1.5 | Deploy: phone OTP for all three roles, Railway, R2, the Telegram webhook | A public URL with demo logins |
| 5 | 1.5 | Simulated pilot, the feedback loop, handover docs, demo video | The submission pack |

> If v2 falls behind, cut in this order: the second lab-eval version, then chart polish, then lab reports entirely. **Never cut** guardrails, evals, the approval step, the SOS alarm or deployment.

## 13. Submission pack checklist
- [ ] Public GitHub repo with a real commit history and a README that runs locally in under 10 minutes
- [ ] Live URL plus demo login (or a screen recording)
- [ ] 2-minute demo video
- [ ] One-page case study
- [ ] Discovery notes for every session, names removed
- [ ] Eval report: size, metrics, scores per version
- [ ] Architecture diagram
- [ ] Runbook and known limitations
- [ ] Message from the proxy customer, or a note that the customer was simulated

## 14. Known limitations (for now)
- Telegram only. If Telegram is down, reminders fail; they are logged and counted, but there is no SMS fallback.
- Telegram instead of WhatsApp: the parent has to have Telegram and tap Start once. Many Indian parents use WhatsApp but not Telegram, so this is a real adoption cost (Meta blocked WhatsApp without business verification).
- A bot can't message anyone first: until the parent taps Start on their link, nothing can be sent to them.
- One `api` and one `worker` instance on Railway. If either crashes, Railway restarts it, but there's no redundancy.
- Data is stored in Singapore, not India. The DPDP Act allows transfers abroad unless the government restricts that country, but it's stated openly in the consent message and the case study. Moving to an India region later is a hosting change, not a code change.
- Railway Postgres backups depend on the plan. A nightly `pg_dump` (GitHub Action to R2) is the fallback if time allows.
- A handwritten prescription can be misread. The approval step is the safety net, not the model.
- The pilot is too short to show long-term adherence trends.
- Only one worker may run at a time: the reminder steps don't lock rows, so two workers could send a reminder twice. Railway runs one instance.
- A reminder more than 60 minutes late (for example after the worker was down) is not sent, to avoid a double dose. The dose shows as `skipped` and the count is logged.
- A medicine approved after its dose time starts the next day (no reminder for a time that has already passed).

## 15. Open questions
1. Project name: **CareBridge** or **Sahaara**?
2. ~~Who is the proxy customer?~~ Decided: a simulated customer (16 Dec 2026), after first choosing own family.
3. Mentor OK on handling a real parent's medicine data in the live pilot (with consent; synthetic data everywhere else)?
4. ~~Domain for HTTPS~~: not needed; Railway's `*.up.railway.app` URL has HTTPS.
