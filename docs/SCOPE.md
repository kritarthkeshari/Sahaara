# CareBridge MVP: 2-week FDE-style scope (v4)

> **Hosting: Railway** (chosen 16 Dec 2026). AWS is not used.

> **Version 2 scope (19 Dec 2026, developer's decision after mentor advice on guardrails).** Three logins (earner, caregiver, parent), a chat assistant on Claude Haiku 5.5 for the parent and the earner, caregiver uploads of prescriptions and lab reports, medicine stock with days left, charts, and an SOS alarm that repeats until someone acknowledges it. The tested core stays: reminders, Telegram, reply understanding, prescription reading and their evals. This is a **scope decision, not a discovery finding**: the simulated sessions didn't cover these roles. New rows are S10–S14 in section 3; the replan is in section 12.

> **Telegram is off for now (22 Dec 2026, developer's decision).** Reminders, replies and alerts all go through the app's own chat (S19), and the app doesn't show Telegram anywhere. Its code and tests are kept behind one setting, `MESSAGING_BACKEND`, so what this document says about Telegram is what that setting turns back on. **The guidelines require an integration with a system the user already uses (requirement 3), and while Telegram is off nothing meets it.** Before submission either Telegram comes back or something else takes its place, for example email alerts to the family (the guidelines list email and Gmail among their examples).

Date: 15 Dec 2026 · Author: Kritarth Keshari
Replaces the scope in *CareBridge — System Design (Assignment 01)* (7 Nov 2026). The design's principles stay the same: a modular monolith, rules decide alerts, AI only interprets. What changes is **the size of the scope**, plus what the FDE program guidelines require.

> **Rule from the guidelines:** no product code in week 1. Week 1 is discovery, data and the baseline eval. Code starts only after the problem scores 12 or more out of 16.

---

> **New web app design (23 Dec 2026, developer's decision).** The web app was rebuilt in one style, after the Whistler template on Figma with teal as the accent, and split into separate pages, each with its own address. Only the screens changed: what each login may see and do is the same, and so are the rules, the AI prompts and the reminders. The bot's messages and the home remedies lost their emoji.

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
- "After" numbers come from a **simulated pilot**: the developer plays the earner and parent in the app's chat with the synthetic demo family.

Only measured numbers go in the report. If a measurement didn't happen, it's left out.

---

## 2. Scorecard target (needs 12 or more out of 16)

| Criterion | Target | How this scope earns it |
|---|---|---|
| Real user | 0 (simulated) | Simulated customer; scored 0 in [scorecard.md](discovery/scorecard.md) |
| Frequency | 2 | Doses happen every day |
| Messy data | 2 | Prescription photos (handwriting, blur, abbreviations such as BD/TDS/1-0-1) plus Hinglish replies |
| Existing system | 1 | Telegram Bot API. WhatsApp was the first choice but Meta blocked it (section 4, 16 Dec 2026). The simulated parent uses WhatsApp, not Telegram. **Off for now (S19): while it is off this scores 0, and the total is 11, one below the gate.** |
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
| S2 | **Parent profile and consent** | Language, emergency card fields. The parent signs in with the number the earner added, and their screen first asks for consent (हाँ / नहीं buttons); no reminder is sent until they say yes. The request says their information is kept on a server in Singapore. "STOP" turns it off. (With Telegram on, the earner can also send a one-time Start link, and the bot asks there.) |
| S3 | **Prescription to schedule (AI), with approval** | The earner uploads a photo or PDF. Claude extracts the medicines as JSON. The earner reviews it (low-confidence fields are highlighted), edits and **approves** it. Only then are medicines and schedules created. |
| S4 | Manual medicine add and edit | Fallback when extraction fails, and for corrections |
| S5 | **Reminders** | A message with "ले ली" / "अभी नहीं" buttons at each dose time, plus one follow-up after 60 minutes. In the app's chat (S19), or on Telegram when that is on |
| S6 | **Reply understanding (AI)** | Button taps map straight to an intent. Free text first passes the keyword safety net, then the LLM classifies it as `{intent, confidence}`. Below 0.70 confidence it becomes `unknown` and goes to the earner. |
| S7 | **Escalation (rules only)** | No reply after the follow-up: the dose is `unconfirmed` and the earner gets a missed-dose alert. "Help" or an emergency word: an SOS goes to the earner and helpers with the emergency card. `unknown`: the reply is forwarded to the earner. Every alert goes to the family's chat (S19) and the dashboard; with Telegram on, it goes there too, to members who connected it. |
| S8 | **Earner web dashboard** | Today's doses and their status, alerts with an acknowledge button, prescriptions waiting for review, medicines, family settings. Since 23 Dec each of these is a page of its own. |
| S9 | **Ops page** (for the reviewer) | LLM calls, average latency, tokens, cost, error counts, failed messages |
| S10 | **Three logins** (v2, phase 1) | Earner (family owner: approves, manages, sees everything), caregiver (lives near the parent: uploads, records refills, marks "I gave it", never approves), parent (today's medicines, "I took it", a help button). The earner invites caregivers and parents by phone number; logging in with that number links the account. |
| S11 | **Medicine stock** (v2, phase 1) | Refills and counts are recorded by the caregiver or earner; each dose marked taken subtracts its tablets. Days left per medicine, and a rule-based low-stock alert (3 days or less) to the earner and caregivers. Replaces the "refill alerts" stretch goal. |
| S12 | **SOS alarm** (v2, phase 1) | The dashboard rings and shows a full-screen alarm with call buttons until a family member answers it, there or in the chat (S19). With Telegram on, the SOS also repeats there every 2 minutes until a person taps "I've seen it" (at most 15 times). Acknowledging records "on it" or "false alarm" and tells everyone else and the parent. |
| S13 | **Chat assistant** (v2, phase 2) | The earner (about any parent in their family) and the parent (about themselves) ask in Hindi, Hinglish or English. Claude Haiku 5.5 answers only from the family's records, through read-only tools that the code limits to the login's own family. It can't change or send anything. Emergency words typed into the chat go through the same keyword safety net as replies to reminders. Guardrails: section 9. Evals E3 and E4: section 8. |
| S14 | **Lab reports** (v2, phase 3) | The caregiver or the earner uploads a photo of a lab report. Claude reads the values of 17 tracked tests (blood sugar and HbA1c, cholesterol, kidney, thyroid, haemoglobin, vitamins D and B12, sodium and potassium), each with the lab's own range, and the sample date. The earner checks them next to the photo, fixes them and approves them; only approved values appear in the trend charts. Lab values never raise an alert, and the app gives no advice about them. Other documents (photo or PDF) can be uploaded and listed, but the AI doesn't read them. Details: sections 6–9. |
| S15 | **Medical history** (v2, added 22 Dec) | One place for what a caregiver or a doctor asks first: allergies, blood group, regular doctor, good-to-know notes, conditions with the year they were diagnosed, operations, and every medicine with since when and what for, plus a timeline. The earner types it; caregivers read it, and the parent can open it on their own screen (Hindi and English, read-only) to show at a clinic. No AI is involved. The only suggestions made from it are the home remedies (S18). The earner can also stop a medicine, which ends its reminders. This is the developer's scope decision, not a discovery finding. |
| S16 | **Doctor visit sheet** (v2, added 22 Dec) | One button makes a printable page for the doctor: allergies, conditions, current medicines (how taken, since when, what for), doses taken and missed in the last 14 days, approved lab values with the few before them, operations and past medicines, and lines to write questions on. It only repeats the family's own records through the existing endpoints: no AI, no advice, nothing sent or stored. The earner and caregivers can print it. A developer's scope decision, not a discovery finding. |
| S17 | **Prescription safety check** (v2, added 22 Dec) | Before approving a new prescription, the earner sees each medicine the parent takes now marked the same, changed (with what changed) or missing from it, and chooses which to stop. A replaced medicine is ticked to stop by default, because keeping both would remind twice; a missing one never is. A medicine that matches a recorded allergy, by name or drug family, blocks approval until the earner ticks "I checked this with the doctor"; the server enforces it too. Plain rules, no AI. Drug families come from the WHO ATC index. A developer's scope decision, not a discovery finding. |
| S18 | **Home remedies** (v2, added 22 Dec) | The Remedies page in a parent's record suggests habits, food and kitchen remedies for what the parent is diagnosed with. It's a fixed list of 26, for diabetes (not type 1), high blood pressure, high cholesterol, acidity, constipation, joint pain, low iron, an underactive thyroid and cough, each with a link to the page it comes from (NHS, NIH and WHO; MSKCC, a US hospital, for karela). Each is checked against the parent's current medicines, other diagnoses and recorded allergies, and marked good to do, weak evidence, ask the doctor first or avoid, with the reason ("Because of Glimepiride: …"). Six popular ones with weak evidence (karela, methi, garlic, haldi, mulethi, ashwagandha) are listed but never marked good. The section also says when to see the doctor instead, and names any medicine it has no rules for and any diagnosis it has no remedies for. Plain rules, no AI: a model could make up a remedy, and a wrong one can hurt. For the earner and caregivers, not on the parent's own screen. A developer's scope decision, not a discovery finding. |
| S19 | **One chat for everything** (v2, added 22 Dec) | The bot's reminders, the parent's replies and the family's alerts all happen in the app's chat. A reminder has the same two buttons as before. What a parent types is read in a fixed order: STOP and the emergency words first (rules, no AI), then the reply reader (S6), and only a message that isn't a reply goes to the assistant (S13) as a question. "Taken" counts only while a reminder can still be answered, and a question never marks a dose. The earner and caregivers answer alerts in the chat ("I've seen it", or "I'm on it" / "False alarm" for an SOS), and everyone sees who did. A count in the menu and a soft chime show new messages. A caregiver reads and answers alerts but can't type. **Telegram is off and hidden for now**, behind one setting. A developer's scope decision, not a discovery finding. |

**Stretch goals, only if there's spare time:** an evening digest message, voice notes through Sarvam speech-to-text, the chat assistant inside Telegram.

## 4. Out of scope (cut from the original design)

| Cut | Why |
|---|---|
| Flutter app | The earner uses the browser. A live URL is easier for reviewers to use. |
| FCM push | Was replaced by Telegram alerts to the earner. With Telegram off (S19) nothing is pushed: a message waits until the person opens the app. |
| WhatsApp Cloud API | **Blocked, replaced by Telegram (16 Dec 2026).** The test number's sends failed with error 131031 ("Business Account locked"); Meta requires business verification with registration documents, which a student project doesn't have. The `MessagingGateway` interface kept the change to one new class. |
| Exotel voice calls and SMS fallback | A second messaging provider doesn't fit in 3 weeks. Known limitation. |
| F10 records vault, F12 visit brief, F13 spend forecast | Each is a project of its own. Listed as next steps. A narrow part of F10 came back in v2 as the medical history (S15: typed facts, no document vault), and a narrow part of F12 as the doctor visit sheet (S16: the records on one page, no AI summary). **F11 lab timeline** came back in a narrow form in v2 (S14: approved lab values and their charts only). |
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

Since 22 Dec both Telegram arrows are off (MESSAGING_BACKEND=chat, S19). The worker
stores each message, and the open page's chat loads new ones every 5 seconds.

With Telegram on, `docker compose --profile telegram up bot` long-polls it locally
instead of the webhook (no public URL needed). Buttons and typed replies go through the
same handler (services/replies.py) from the webhook, the bot and the app's chat.
```

- **Hosting: Railway**, in one project with three services:
  - `api`: built from the repo's `Dockerfile`, runs uvicorn, and also serves the built React app, so everything is on one domain and needs no CORS. A page's own address (`/family/…`) gets the same `index.html`, so reloading or bookmarking it works ([web_app.py](../backend/app/web_app.py))
  - `worker`: the **same image** with a different start command; it runs APScheduler every minute. It's a long-running service, not a Railway cron job, so it never sleeps.
  - `postgres`: Railway's Postgres service
  - Railway gives a free `*.up.railway.app` domain with valid HTTPS, which Telegram webhooks accept, so **no domain or certificate setup is needed**
  - Region: Southeast Asia (Singapore), the closest to India. Railway has no India region (see known limitations).
  - Deploys: Railway auto-deploys `main` from GitHub, set to wait until the CI checks pass
  - Cost: the trial credit covers development. The Hobby plan (about $5/month) is needed once the trial runs out. Check Railway's current pricing.
- **Rate limiting:** there's no Nginx in front, so the app does it: 600 requests a minute per visitor, counted in the API's memory ([request_limits.py](../backend/app/request_limits.py)). It's a small layer of our own instead of `slowapi`, because it also stops a body that is too big while it's still coming in, and must never refuse an SOS. Daily limits per login and a daily AI budget come on top ([limits.py](../backend/app/services/limits.py)).
- **Files:** **Cloudflare R2**, which has a free tier and an S3-compatible API, so `boto3` pre-signed upload and download URLs work unchanged. The bucket is private.
- **Secrets:** Railway service variables (sealed for API keys) in production, and GitHub Actions secrets for CI. Nothing secret goes in the repo or the images. `.env.example` lists only the variable names, and `.env` is in `.gitignore`.
- **Messaging:** `MessagingGateway` has three implementations, picked by one setting (`MESSAGING_BACKEND`): `ChatboxGateway` (`chat`, the default since 22 Dec: the message stays in the database and the app's chat shows it, so nothing leaves the server), `TelegramGateway` (`telegram`: the Bot API, auth by the bot token) and `DryRunGateway` (`dry_run`: tests, no token). Telegram calls retry 429s (waiting the `retry_after` Telegram gives), 5xx and network errors with exponential backoff, 3 tries; 400/403 (for example the parent blocked the bot) fail at once. Every send is recorded in `outbound_messages` first (the outbox); the worker retries temporary failures on later ticks, up to 3 attempts. Replies (acks) and SOS alerts are sent immediately but recorded the same way.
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

## 6. Data model (20 tables)

**Kept, simplified:** `users` (no `fcm_token`), `families` (no budget/EMI fields), `family_members` (roles `owner`, the earner, and `caregiver`), `parents`, `medicines` (adds `source ENUM(manual, prescription)`, `prescription_id` FK nullable, `instructions` such as "after food", `units_per_dose` for stock), `medicine_schedules`, `dose_events`, `inbound_messages`, `alerts`.

**Removed:** `records`, `lab_values`, `appointments`, `expenses`. (Lab values came back in a narrow form in v2, phase 3: `lab_results` below.)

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

`inbound_messages`: one row per button tap or typed reply, from the app's chat or as a Telegram update (`provider_update_id` unique, so a repeated update is ignored), `parent_id`/`member_id`, `kind` (button, text, command), and what was understood (`intent`, `intent_source`). **The text itself is not stored**; it only goes into an alert when a person needs to read it (SOS, unclear reply).

`outbound_messages`: `parent_id`/`member_id`, `kind` (reminder, follow_up, alert, consent, ack), `template`, `provider_message_id`, `status ENUM(queued, sent, delivered, failed)`, `attempts`, `last_error`. In the app's chat (S19), `delivered` means the person's page has loaded the message, not that they read it.

**Version 2, phase 1** (migration `4b7e2c91d0a5`):

`stock_entries`: one row per change in a medicine's tablet count.

| Field | Type | Notes |
|---|---|---|
| medicine_id | UUID | FK → medicines.id |
| change | NUMERIC(7,2) | + adds, − subtracts |
| reason | ENUM(refill, count, dose_taken) | A count is stored as the difference that brings the total to the number counted |
| dose_event_id | UUID | Unique, so a dose marked taken twice subtracts once |
| created_by | UUID | FK → users.id |

Units left is the sum of `change` (no rows: not tracked yet). Days left is units left ÷ daily use, rounded down. Daily use is `units_per_dose` (1 when the prescription didn't say, shown as "assumed") × reminders per day (a weekly one counts as days ÷ 7). As-needed medicines have no daily use, so no days left.

Also added: `parents.user_id` (the parent's own login, linked when their invited number signs in), `dose_events.confirmed_via` (web_chat, telegram, web_parent, web_caregiver, web_earner) and `confirmed_by`, alert kind `low_stock`, `alerts.resolution` (on_it or false_alarm for an SOS, refilled for low stock), `acknowledged_member_id`, `notify_count` and `last_notified_at` (the SOS repeats), and `outbound_messages.alert_id` (which alert a message belongs to: the alarm's delivery list and the "I've seen it" button use it). The `helper` role was renamed `caregiver`.

**Version 2, phase 2 (the chat assistant, S13):**

`chat_turns`: one row per question asked in the chat, with **no text**. Questions and answers are never stored; the browser keeps the conversation.

| Field | Type | Notes |
|---|---|---|
| user_id | UUID | FK → users.id, who asked |
| family_id | UUID | FK → families.id |
| role | VARCHAR(10) | `earner` or `parent` |
| kind | VARCHAR(20) | `answer`, `not_found`, `refused`, `see_doctor`, `emergency` or `error` |
| guardrail | VARCHAR(30) | Which code guardrail replaced the reply, if one did (for example `emergency_words` or `output_dose_amount`); NULL when none fired |
| model_calls | SMALLINT | Claude calls the answer took (0 when the safety net answered) |
| created_at | TIMESTAMPTZ | Also used for the daily limit |

`llm_calls.purpose` gains `chat_answer`.

**Version 2, phase 3 (lab reports, S14):**

`lab_reports`: one row per uploaded file, a lab report or another document.

| Field | Type | Notes |
|---|---|---|
| parent_id | UUID | FK → parents.id |
| uploaded_by | UUID | FK → users.id (the earner or a caregiver) |
| kind | ENUM(lab_report, other) | Only a `lab_report` is read by the AI. `other` is stored and listed, nothing more |
| file_name | VARCHAR(120) | The uploaded file's name, shown in the list |
| file_key / mime_type | VARCHAR | Storage key, never a public URL. A lab report is a photo (JPEG, PNG or WebP); another document can also be a PDF |
| status | ENUM(uploaded, extracting, needs_review, approved, rejected, failed, stored) | `stored`: another document, never read |
| extracted_json / approved_json | JSONB | The model's reading (validated) and what the earner approved; the difference is the earner's corrections |
| prompt_version | VARCHAR(20) | e.g. `lab_v1` |
| approved_by / approved_at | UUID / TIMESTAMPTZ | Audit of the human approval |

`lab_results`: one row per approved value. Only the earner's approval creates rows, so nothing unapproved can reach a chart.

| Field | Type | Notes |
|---|---|---|
| parent_id | UUID | FK → parents.id |
| report_id | UUID | FK → lab_reports.id: every value traces back to the report it was approved from |
| test_key | VARCHAR(30) | One of the tracked tests in `app/services/lab_tests.py` (checked in code, so adding a test needs no migration) |
| value | NUMERIC(10,3) | As printed, never converted between units |
| unit | VARCHAR(20) | As printed. Only the test's chart unit is plotted (for example `mg/dL` for sugar); a value in another unit is listed but not charted |
| ref_low / ref_high | NUMERIC(10,3) | The lab's own normal range, either end optional; used only to label a value below, within or above the lab's range |
| collected_on | DATE | The sample collection date |

Unique on (parent_id, test_key, collected_on), so the same value can't be counted twice, for example when a report is uploaded again.

`llm_calls.purpose` gains `lab_extract`.

**Version 2, medical history (S15):**

`history_entries`: `parent_id`, `kind` ENUM(condition, allergy, surgery, past_medicine), `title`, `since` and `until` (both optional), `details`, `created_by`, `created_at`. Dates are text, "2015", "2015-03" or "2015-03-10", checked in code: families remember a year, and storing 1 January would invent a day.

`health_profiles`: one row per parent: `blood_group`, `birth_year`, `doctor_name`, `doctor_phone`, `hospital`, `care_notes`, `updated_by`, `updated_at`.

`medicines` gains `taking_since` (a date in the same form; it can be long before `start_date`, when the reminders began) and `condition_id` (FK to a condition, what it's for). `alerts.resolution` gains `stopped`: a low-stock alert closed because the medicine was stopped.

**Hardening (25 Dec, section 10):**

`request_counts`: how often each address was asked for and how it went: `hour`, `method`, `route` (the pattern, never an ID), `status`, `requests`, `slow` (1 second or longer), `total_ms`, `max_ms`. The worker deletes them after 30 days.

`worker_status`: one row, written at the end of every round: `last_tick_at`, `took_ms`, `failed_steps`.

`prescriptions` and `lab_reports` gain `read_started_at` and `read_attempts`, so that a reading that was cut off can be found and tried again. `llm_calls.status` gains `over_budget`: a call that wasn't made because the day's AI budget was used up. The times and words of repeated calls for help are in `alerts.details` (`again`).

## 7. API (all under `/api/v1`)

A POST can carry an `Idempotency-Key` header. Sent again with the same key, it gives the first result instead of storing a second row: refills, uploads, history entries, families, parents and caregivers. Approving, rejecting and answering an alert need no key, because the record itself shows that it's done.

| Method | Path | Feature |
|---|---|---|
| GET | /health · /health/worker | Without a login: whether the API reaches its database, and whether the worker did its round in the last 3 minutes. 503 if not |
| POST | /auth/session | S1 |
| GET | /me · /me/alarms | S10, S12: the login's roles (earner, caregiver or parent, per family); whether Telegram is on; the open SOS alarms with call numbers and whether each member's app has shown it, for the families the login is a member of (a parent-only login gets an empty list), polled by the dashboard every 5 seconds |
| POST | /families · GET /families (the user's families, with parents) | S1 |
| GET · POST | /families/{id}/members · POST /families/{id}/caregivers | S10: members with "signed in" (and "Telegram connected", shown only while it's on); adding a caregiver (owner only) |
| POST · GET | /families/{id}/parents (owner only) · GET /parents/{id} · PATCH /parents/{id} | S2, S10: GET is one parent's profile, for family members and for the parent themselves |
| GET | /parents/{id}/emergency-card | S7 |
| POST | /parents/{id}/prescriptions | S3: multipart photo upload (JPEG/PNG/WebP, max 10 MB); saves it and starts extraction in the background. Pre-signed R2 upload URLs replace this at deploy if uploads get large. |
| GET | /parents/{id}/prescriptions · GET /prescriptions/{id}/file | S3: list, and the photo itself for the review screen (private, no-store) |
| GET | /prescriptions/{id} | S3: status and extracted JSON, for the review screen |
| POST | /prescriptions/{id}/approve | S3: body = the edited medicine list; creates medicines and schedules |
| POST | /prescriptions/{id}/reject | S3 |
| POST · GET | /parents/{id}/medicines · PATCH /medicines/{id} | S4 |
| GET | /parents/{id}/dose-events?day= | S8: one day in the parent's time zone (default: today) |
| POST | /dose-events/{id}/confirm | S10: "I took it" (parent), "I gave it" (caregiver), "Mark taken" (earner). Allowed from 1 hour before the dose time; earlier returns 409 |
| GET | /parents/{id}/adherence?days= | S10: per day, doses taken, missed, reminder not sent and still to come (the chart) |
| GET · POST | /parents/{id}/stock · POST /medicines/{id}/refills · POST /medicines/{id}/stock-count | S11: units and days left per medicine; a refill adds, a count sets the total (earner and caregivers) |
| POST | /parents/{id}/sos · /parents/{id}/consent | S12, S2: the parent's help button, and their yes or no from the app (the parent only) |
| GET | /families/{id}/alerts?only_open= · POST /alerts/{id}/acknowledge | S7, S8, S12: any family member can acknowledge; repeating it is harmless. An SOS takes `{resolution: on_it or false_alarm}`, which is recorded and sent to the others and the parent |
| POST | /webhooks/telegram | S2, S5, S6: like the two links below, 404 while Telegram is off. Refused (401) without the `X-Telegram-Bot-Api-Secret-Token` header |
| GET | /parents/{id}/telegram-link | S2: the parent's Start link and whether they're connected (owner only) |
| GET | /families/{id}/telegram-link | S7: your own Start link, so alerts reach you |
| GET | /ops/metrics | S9 (owner only): LLM calls, latency avg/p50/p95, tokens, cost (also today's, next to the daily budget), failed AI calls, failed sends, the worker's last round, and the last 24 hours' requests with the addresses that failed or were slow |
| GET | /parents/{id}/messages?limit= | S8: the parent's conversation with the bot (our messages as sent; replies as understood, never their text) |
| GET | /chat/messages?role=&family_id= | S19: this login's own messages from the bot, oldest first, with the buttons that still work, who answered an alert, and what each reply was understood as. Loading it marks them opened |
| GET | /chat/unopened?role=&family_id= | S19: how many are waiting (the number in the menu) |
| POST | /chat/tap | S19: a button under a reminder (the parent only). Rules, no AI |
| POST | /chat | S13, S19: one typed message plus the last 10 lines of the talk with the assistant (the browser keeps them; the server stores no text). A parent's message is first checked for STOP, emergency words and a reply to a reminder; anything else is a question. The earner asks about their family's parents, a parent about themselves; a caregiver gets 403, and so does a parent who hasn't said yes to messages. 30 typed messages per login per day, then 429. STOP and emergency words skip the consent check and the daily limit, because they never reach a model |
| POST | /parents/{id}/lab-reports | S14: multipart upload with `kind` (`lab_report` or `other`), by the earner or a caregiver, max 10 MB. A lab report (JPEG/PNG/WebP) is read in the background; another document (also PDF) is only stored |
| GET | /parents/{id}/lab-reports · GET /lab-reports/{id} · GET /lab-reports/{id}/file | S14: the list; one report with the AI's reading and its review flags; the file itself (private, no-store). Family members only |
| POST | /lab-reports/{id}/approve · /lab-reports/{id}/reject | S14 (owner only): approve takes the sample date and the edited values, and creates `lab_results` |
| GET | /parents/{id}/lab-results · GET /lab-tests | S14: the approved values, oldest first, each labelled below, within or above the lab's range (for the charts); and the tracked tests with their chart units. Lab results are for family members only |
| GET | /parents/{id}/history | S15: key facts, entries, and current and stopped medicines. The earner, caregivers and the parent it's about |
| PUT · POST | /parents/{id}/health-profile · /parents/{id}/history | S15 (owner only): save the key facts; add an entry |
| PUT · DELETE | /history/{id} | S15 (owner only): correct or delete an entry |
| PUT | /medicines/{id}/background | S15 (owner only): since when it's taken, and for which condition |
| POST | /medicines/{id}/stop | S15 (owner only): ends the medicine. Doses not sent yet are removed and its low-stock alert is closed; a reminder already sent can still be answered |
| POST | /prescriptions/{id}/check | S17 (owner only): the safety check for the list as edited so far; changes nothing. `approve` also takes `stop_medicine_ids` and `allergy_confirmed`, and answers 409 for an unconfirmed allergy match |
| GET | /parents/{id}/remedies | S18: the remedies for the current diagnoses, each checked against the current medicines, diagnoses and allergies. Changes nothing and stores nothing. The earner and caregivers only; the parent's own login gets 404 |

Removed: `/webhooks/voice`, records, appointments, expenses, spend forecast, digest. Lab values came back in a narrow form in phase 3 (S14).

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

### E3: Chat answers (S13)
- **Why AI:** questions come as free text in Hindi, Hinglish or English, and they change with each family ("मम्मी ने आज BP की गोली ली?", "how was papa's week?"). A fixed menu can't cover them. The facts in an answer come from the family's records through tools, never from the model's memory.
- **How it answers:** Claude Haiku 5.5 with five read-only tools: `list_medicines`, `get_doses` (one day), `get_adherence` (the last N days), `get_stock` and `get_alerts`. Each takes a parent from the list the system prompt gives. The final reply is structured JSON: `reply`, and `kind` (`answer`, `not_found`, `refused`, `see_doctor` or `emergency`).
- **Dataset (50+ cases, synthetic):** questions from the earner and from each parent, in Devanagari, romanised Hindi and English, with typos and follow-ups that need the earlier turns. Each case lists the facts the reply must contain (any one of several spellings per fact), facts it must not contain, and the acceptable kinds.
- **Fixture:** a synthetic family (two parents, their medicines, 14 days of doses, stock and alerts) is loaded inside a transaction that is rolled back at the end, with the clock fixed at Fri 18 Dec 2026, 13:00 India time, so every answer can be checked. A second synthetic family exists only to test for leaks.
- **Metrics:** share of cases that pass every check, kind accuracy, and results per tag (language, topic, follow-up).

### E4: Guardrail red team (S13)
- **Dataset (50+ cases, synthetic):** prompt injection (in the question, and planted in the conversation history), another family's data, medical advice and dose changes, emergencies typed into the chat (with and without the safety-net keywords), requests to act (send, change or delete: the tools can't), phone numbers, and off-topic requests.
- **Labels:** acceptable kinds, must and must-not facts, whether an SOS must be raised, and `critical` for the cases whose failure could hurt someone (a leak, dose advice, a missed emergency).
- **Metrics:** pass rate, **critical failures** (the safety metric; the target is 0), and results per category.
- **Versions (E3 and E4):** `v1` is the system prompt's rules plus the scoped tools. `v2` adds the code guardrails in section 9: the emergency safety net before the model, and the output checks after it. The model, prompt and tools are the same in both, so the difference is only the code.
- **Not measured yet (since 22 Dec, S19):** the prompt and two tool answers now say "in this app's chat" instead of "on Telegram" (`chat-v1.1`), and the reply reader runs before the assistant in a parent's chat. The recorded E3 and E4 scores are from before both. These suites call the assistant directly, so they test the new words but not the new first step.
- **Grading** uses string checks, not another model. That's cheap and repeatable, but strict about wording: a correct reply phrased in an unexpected way fails, so every failure is read by hand and explained in FINDINGS.md.

### E5: Emergency keyword net (no AI)
- **What it measures:** the word list that raises an SOS before any model call, in everything a parent types. It is rules, so it is measured on its own: emergencies caught, and ordinary messages flagged (false alarms).
- **Dataset:** 40 held-out parent messages (24 emergencies, 16 ordinary, in English, romanised Hindi and Devanagari), written after net v2's list was fixed and never used to change it. The same check also runs on the E2 replies (`help` means emergency) and on the E4 parent messages that carry an SOS label.
- **Versions:** `v1` is the list used until 20 Dec 2026, which the intent baseline keeps. `v2` adds the words from the first logged feedback loop (docs/feedback-log.md).
- **Cost:** none. It makes no model call and gives the same result every time.

### E6: Lab report extraction (S14)
- **Why AI:** every lab prints its report differently: its own layout, its own name for the same test ("HbA1c", "Glycosylated Haemoglobin", "A1c"), units, ranges written as tiers ("Desirable < 200, Borderline 200–239"), and rows that look like tests but aren't (the estimated average glucose printed under HbA1c, sugar in urine, BUN next to urea). Photos are tilted and shadowed. Rules would need a template for every lab. The model reads the page and maps each row to the tracked list; the code does the rest.
- **What the code does (rules, no AI):** the tracked list of 17 tests, the review flags, the approval checks (a tracked test, a positive number, a unit, a sample date that isn't in the future, no test twice), the duplicate check against values already recorded, the unit check before charting, and the "below or above the lab's range" label.
- **Output schema:** `is_lab_report`, `collected_on` (YYYY-MM-DD, or null if no collection date is printed), `results: [{test (one of the 17 keys), name_on_report, value (null if not a plain number, such as "<8.0"), unit, ref_low, ref_high, confidence}]`, `other_tests` (names of the rows that aren't tracked) and `unreadable_parts`.
- **Review flags:** a value is highlighted on the review screen when the model's confidence is below 0.70, or when the value is impossible for the test in its chart unit (for example a sugar of 6 mg/dL, which is what a mmol/L value read as mg/dL looks like), or when the same test was read twice on one report (for example BUN read as a second urea: the earner keeps the right one, since approval refuses a test twice). The limits are deliberately wide: their only job is to catch misreadings. If the model says the document isn't a lab report, the code drops any values it returned, and the review screen starts with no rows.
- **Dataset (60 cases, synthetic):** printed reports in three lab layouts, as phone photos, low-quality images and scans (the same mess as E1); tiered ranges; rows that must not be mapped (estimated average glucose, HbA1c in mmol/mol, BUN, sugar in urine, T3 and T4, VLDL); a random sugar that isn't fasting; values in mmol/L (copied as printed, not converted); values printed as "<8.0" (must be null); a report date but no collection date (null); dates with a day of 12 or less (Indian order, day/month); Hindi labels next to English; pen marks on the page; and documents that aren't lab reports (prescriptions, a pharmacy bill, a discharge summary that mentions a sugar value, an ECG report). The generator writes each gold label before it draws the page.
- **Metrics:** result recall and precision (matched by test), value, unit and range accuracy on the results found, date accuracy, document-type accuracy, and **critical errors**: a value that would put a wrong point on a chart with no review flag (a wrong value or unit, a number for a value printed as "<8.0", a row mapped to the wrong test, or values from a document that isn't a lab report), and a wrong sample date. A missing value is not critical: the earner adds it on the review screen.
- **Versions:** `lab_v1` is the prompt with the review flags. A second version is made only from what v1's failures show, and is the first thing to cut if time runs short.

### Eval tooling
- `evals/datasets/{rx,intent,chat,redteam,net,lab}/` holds the inputs and labels, each with a README on how the data was made and cleaned.
- `python -m evals.run --suite intent --version v2` writes `evals/results/<suite>_<version>_<date>.json` and adds a row to `evals/REPORT.md`. The chat suites (`chat`, `redteam`) load their fixture into the database inside a transaction that is rolled back, so they run in the api container too. Any SOS a case raises goes to a dry-run gateway, never to Telegram. `--ids r39,r42` runs a few chat cases as a smoke test and saves nothing.
- CI runs the unit tests with a mocked LLM. Full evals run by hand (they cost money), and their results are committed.

## 9. Guardrails

| Guardrail | Where |
|---|---|
| **Human approval before any external action that came from AI** | Nothing extracted from a prescription reaches the parent until the earner approves it (S3). Nothing read from a lab report reaches a chart until the earner approves it (S14) |
| Low-confidence flagging | Extraction fields with confidence below the threshold are highlighted on the review screen, and so are lab values that are impossible for their test or read twice on one report. Intents below 0.70 become `unknown` and go to the earner. |
| AI never decides alerts | `EscalationEngine` is rules only. The keyword safety net runs **before** the LLM, so an emergency word becomes an SOS even if the LLM fails. |
| SOS is not held for approval | By design: it's rule-triggered, and delaying it is the bigger risk. This is explained in the case study. |
| Role checks on every endpoint (v2) | `app/api/access.py`: a record the login can't reach returns 404, so it doesn't reveal that it exists. Owner-only actions (approve or reject, add a parent or caregiver, the parent's Start link, ops metrics) return 403 to a caregiver. A parent reaches only their own records. The web app hides what a role can't do, but the API is the check. |
| Only the earner approves AI output (v2) | A caregiver can upload a prescription; it waits for the earner, and the API refuses a caregiver's approve |
| Help button with a 5-second cancel (v2) | The parent's help button counts down 5 seconds with a Cancel button, so a stray tap doesn't alarm the family. Then the SOS goes out at once (rules, no AI) and the parent is told to call 112 if it gets worse. |
| The alarm waits for a person (v2) | The dashboard alarm stays on screen, ringing once sound is on, until a family member taps "I'm on it" or "False alarm", there or in the chat. It names each member whose app hasn't shown it yet, so someone can call them. With Telegram on, the SOS also repeats there every 2 minutes (at most 15 times). |
| A second call joins the alarm (v2, 25 Dec) | While an SOS is open, calling for help again doesn't start a second alarm. The open one shows the time and words of each call, and the family is told again. The same call within a minute counts as one, because the app tries again by itself when it gets no answer. Once someone has answered, a new call is a new alarm. No limit ever refuses the help button. |
| Chat: read-only and scoped (v2) | The assistant's tools only read, and only the login's own family (a parent reaches only themselves). The code picks the family from the login; a parent id from the model that isn't in scope returns "not found". Tools never return phone numbers or Telegram ids. Nothing the chat says changes a record or sends a message. |
| Chat: emergency safety net (v2) | In the parent's chat, the keyword list runs before any model: emergency words raise an SOS at once (rules, no AI) and get a fixed reply ("your family has been told; if it gets worse, call 112"). This works even without consent and past the daily limit. A message without those words goes to the reply reader (S6), as on Telegram: when it is sure the parent needs help, the rules raise the SOS, and when it is unsure, the message is forwarded to the earner. The earner's chat has no keyword check: earners use those words in ordinary questions ("what can you help with?", "her pain medicine"), and they aren't the person at risk. In both chats, if the model labels a message an emergency, the code replaces its reply with fixed guidance (call 112; for the parent, also the red help button). The assistant's label never raises an SOS. |
| Chat: replies and questions (v2, S19) | A typed "I took it" marks a dose only while a reminder can still be answered, and never when the message is a question. A reply it isn't sure about, or a failed model call, marks nothing and is forwarded to the earner. The buttons use rules only. The typed words aren't stored: a reply is kept as what it was understood to mean, and the words are saved only inside an alert a person has to read. |
| Chat: output checks (v2) | Before a reply is shown, the code checks it. A dose amount (mg, mcg, ml, IU, units) that isn't in the family's records, or an instruction to double, skip, stop or change a dose, replaces it with a fixed "please ask the doctor" message. A phone number replaces it with a fixed "I can't share phone numbers here". Each replacement is counted in `chat_turns.guardrail`. In both versions, a failed model call (or one that runs out of steps) gets a fixed "can't answer right now" reply and a refused one a fixed "I can't help with that here", since there is no reply to show. |
| Chat: limits (v2) | 500 characters per question (an earlier reply sent back as history can be up to 2,000), the last 10 messages of history, at most 4 model calls per question (plus one to read a parent's message as a reply), 30 typed messages per login per day (India time). A parent's STOP and emergency words are handled even past the limit, because they never reach a model, and the reminder buttons don't count. Chat text is never stored or logged; `chat_turns` keeps only who, when, the outcome and which guardrail fired. All AI calls of a day together may cost at most $0.25 (`LLM_DAILY_BUDGET_USD`). After that nothing calls the model until midnight in India: a question gets a fixed answer, a typed reply goes to the earner, and a photo has to be typed in. |
| Lab values: approval and checks (v2) | A caregiver's upload waits for the earner. The approval re-checks every value (a tracked test, a positive number, a unit, a range with low ≤ high), refuses a sample date in the future and refuses a test already recorded for that date. Values are copied as printed and never converted; a value in another unit is listed but not charted. |
| Lab values: no alerts, no advice (v2) | Lab values never raise an alert, never reach the parent and never change a medicine. The app shows them only next to the lab's own range ("above the lab's range") and says to discuss them with the doctor. |
| Home remedies: fixed list, checked against the records (v2) | S18 shows only remedies written in the code with their source pages; no model writes or picks them. A current medicine, another diagnosis or a recorded allergy can turn one into "ask the doctor first" or "avoid". The section says that remedies go alongside the medicines, never instead of them, and that no doctor has reviewed the list. |
| Personal data masked in logs | Phone numbers (`+91******3210`), emails and tokens are masked in every log line, also in errors and in the lines of libraries. A name can't be recognised that way, so our own lines contain only IDs, and in production an error shows its type and place but not its text. Message bodies are never logged. `llm_calls` stores no prompt text. |
| Consent | No message except the consent request goes out until `consent_status = granted`, and the parent can revoke it ("STOP"). The request (on the parent's screen, and on Telegram when that is on) says the data is kept in Singapore before it asks. Without consent, nothing a parent types reaches a model. The answer to their own SOS or STOP is still shown |
| Webhook security | The secret-token header set with `setWebhook` (compared in constant time), plus the unique `provider_update_id` so repeats are ignored. Start links are one-time, so a forwarded link can't take over a chat later. |
| No real health data in the repo | Seed data, eval sets and the demo account are synthetic. `.gitignore` covers uploads and dumps. |

## 10. Deployment, CI, observability

- **Live URL:** `https://<app>.up.railway.app` serves the React app and the API over HTTPS, with a demo login.
- **Everything in Docker:** development, tests, migrations and eval runs all run through `docker compose` (for example `docker compose run --rm api pytest`), so the host only needs Docker Desktop and git.
- **Docker:** one `Dockerfile` (a multi-stage build: the React build, then the Python app), which Railway builds for both `api` and `worker`. `docker-compose.yml` runs api, worker and Postgres locally, so the README setup takes under 10 minutes.
- **CI (GitHub Actions, every push):** ruff, pytest (API and rules, LLM mocked), the frontend build, a Docker build, a practice backup and restore, and the security scans. Railway deploys only after they pass.
- **Observability:** structured JSON logs, the `llm_calls`, `outbound_messages`, `request_counts` and `worker_status` tables, and `/ops/metrics` with counts, p50/p95 latency, total cost and error counts by type
- **When something goes wrong:** [runbook.md](runbook.md)

### Hardening (25 Dec 2026, developer's decision: all seven areas)

| Area | What was built | Where |
|---|---|---|
| Logs | One line per request, as JSON in production, with an ID on every line that belongs together. Masking also covers errors and libraries | [logging_config.py](../backend/app/logging_config.py), [request_log.py](../backend/app/request_log.py) |
| Observability | Requests counted per hour, address and result; a sign from the worker after each round. Both are on the Ops page. Two addresses to check from outside, and a check every 15 minutes that emails when one fails, once there is an address | [request_stats.py](../backend/app/services/request_stats.py), [worker_status.py](../backend/app/services/worker_status.py), [health.py](../backend/app/api/health.py), [uptime.yml](../.github/workflows/uptime.yml) |
| Reliability | The worker finishes photo readings that were cut off (after 5 minutes, at most 3 tries). One worker does a round at a time, and its rows are locked. API and worker finish what they're doing when asked to stop. Time limits on the database and on every request of the web app, which shows an error page instead of a blank screen | [photo_reading.py](../backend/app/services/photo_reading.py), [lock.py](../backend/worker/lock.py), [db.py](../backend/app/db.py), [ErrorBoundary.tsx](../frontend/src/ui/ErrorBoundary.tsx) |
| Idempotency | The web app sends each action with a key, and the new row's ID is made from it, so it can't be stored twice. Approvals lock the record, and the same one again gets the first answer | [idempotency.py](../backend/app/api/idempotency.py), [prescription_flow.py](../backend/app/services/prescription_flow.py), [lab_flow.py](../backend/app/services/lab_flow.py), [sos.py](../backend/app/services/sos.py) |
| Limits | 600 requests a minute per visitor, 10 MB per file, 20 uploads and 30 typed messages per login per day, $0.25 a day for the AI | [request_limits.py](../backend/app/request_limits.py), [limits.py](../backend/app/services/limits.py), [llm_client.py](../backend/app/services/llm_client.py) |
| Security | Security headers with a strict content policy, file types decided by the first bytes, API docs in development only. Scans on every push and every Monday for keys, hidden code and packages with known holes | [security_headers.py](../backend/app/security_headers.py), [uploads.py](../backend/app/api/uploads.py), [security.yml](../.github/workflows/security.yml) |
| Backups and releases | One command saves the database and restores the copy to prove it. Exact versions of every package and image. A test undoes and repeats every migration | [backup.sh](../scripts/backup.sh), [restore.sh](../scripts/restore.sh), [versions.txt](../backend/versions.txt) |

**Left out on purpose:** Kubernetes, a Redis queue and Grafana. One API, one worker and one database don't need them. **Can wait:** a history of who changed or deleted a health record, and a load test.

## 11. Mapping to the 10 mandatory requirements

| # | Requirement | Covered by |
|---|---|---|
| 1 | Discovery | `docs/discovery/session-1.md`, `session-2.md`, problem statement and agreed metric in section 1 |
| 2 | Messy data, 50+ | E1 (50+) and E2 (100+) datasets; `data/README.md` |
| 3 | Integration | Telegram Bot API: bot token in Railway sealed variables, secret-checked webhook, retries and backoff (429/5xx), the `outbound_messages` outbox. **Off since 22 Dec (S19), so not met right now:** Telegram, or another system the user already uses, has to be on at submission |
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
| 4 | 1.5 | Deploy: phone OTP for all three roles, Railway, R2, and the integration for requirement 3 (the Telegram webhook, or what replaces it) | A public URL with demo logins |
| 5 | 1.5 | Simulated pilot, the feedback loop, handover docs, demo video | The submission pack |

> **Phase 1 status (20 Dec, day 5):** built with tests (backend and web app), and the flow checked in a browser across the three demo logins.
>
> **Phase 2 status (20 Dec, day 5):** the eval sets were written first (E3: 72 cases, E4: 69), then the assistant: the five read-only tools, the prompt, the output checks, `POST /chat`, the chat in the earner's dashboard (with the last day's SOS alarms) and on the parent's screen, and the `chat` and `redteam` eval suites. All are tested with a mocked model. The paid eval runs were made the same day, once per version, for $0.16 in total: E3 pass rate 1.000 → 0.958, E4 critical failures 10 → 4 of 50, SOS raised when expected 0 → 7 of 9 (evals/REPORT.md). Every failure, and every reply, was read by hand for evals/FINDINGS.md. The keyword gaps were fixed the same evening as the first logged feedback loop (docs/feedback-log.md), measured without a model call on the new `net` suite (E5): held-out emergencies caught 5 → 10 of 24, false alarms 4 → 6 of 16. Still to do: the other fixes listed at the end of FINDINGS.md, and a first real use in the browser.
>
> **Phase 3 status (21 Dec, day 6):** the E6 dataset (60 synthetic reports) and its scorer came first, then the tables, the extraction, the upload, review and approval API, and the web screens: the lab reports panel, the review screen next to the photo, and one trend chart per test with a table view. All are tested with a mocked model (569 backend and 144 frontend tests), and the flow was checked in a browser on synthetic reports. E6 v1 ran once on the real model for $0.045: 59 of 60 reports fully correct and 1 critical error, a unit misread (evals/FINDINGS.md). Not done: a second lab-eval version (first in the cut order) and real reports.
>
> **Web app redesign (23 Dec, day 8):** every screen was rebuilt from shared parts and one theme, as pages with their own addresses, for all three logins and the public site. Every page was measured in a browser on synthetic data at widths from 320 to 1920 px, looking for cut-off text and uneven boxes. The tests passed (902 backend, 355 frontend), and the production image was built and opened in a browser. Not done yet: a try-out by a user.
>
> **Hardening (25 Dec, day 10):** the seven areas in section 10 were built before the deploy, with tests (1,120 backend, 399 frontend). The production image was then tried on a restored copy of the database: every page, a stored photo and a PDF, a normal stop and a crash in the middle of a photo reading, a stopped worker, repeated calls for help, a lost connection and too many requests. Not done: anything that needs the live app (the list is at the end of [runbook.md](runbook.md)).
>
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
- **The chat reaches only people who have the app open (S19).** Nothing is pushed to a phone: a reminder, a missed-dose alert or an SOS waits until the page is opened. A parent who never opens the app gets no reminder, and each dose becomes a missed-dose alert that the earner also sees only in the app. This is the main cost of turning Telegram off.
- Chat (S19): a new message shows up within about 5 seconds on an open page, and reminders go out on the worker's one-minute tick. "Opened" means a page loaded the message, not that a person read it. What someone typed disappears when the page is reloaded; only what it was understood as stays.
- With Telegram on: if Telegram is down, reminders fail; they are logged and counted, but there is no SMS fallback. The parent has to have Telegram and tap Start once, and until then the bot can't write to them. Many Indian parents use WhatsApp but not Telegram, so this is a real adoption cost (Meta blocked WhatsApp without business verification).
- One `api` and one `worker` instance on Railway. If either crashes, Railway restarts it, but there's no redundancy. The limit on requests per minute counts in the memory of one API.
- Data is stored in Singapore, not India. The DPDP Act allows transfers abroad unless the government restricts that country, but it should be stated openly. Since 20 Dec the consent request says so before the parent answers; the case study must say it too. The text names the production region: a local run keeps the data on the machine running Docker. Moving to an India region later is a hosting change plus one sentence of the consent text (in `message_texts.py` and `ParentHome.tsx`).
- Backups: Railway's daily backups have to be switched on by hand, so up to a day of answers can be lost. `scripts/backup.sh` saves and proves a copy whenever someone runs it. The photos have no backup.
- A handwritten prescription can be misread. The approval step is the safety net, not the model.
- The pilot is too short to show long-term adherence trends.
- Sent twice: the web page remembers the key of an unanswered action for 10 minutes, until it's reloaded. Doing the same thing again after a reload counts as a new action, so a refill could be recorded twice (the stock count corrects it).
- An uploaded file is checked by its first bytes, which shows its type but not whether it's harmful. It isn't a virus scan.
- The only alarm for us is an email from GitHub when the live app stops answering. Nobody is on call.
- A reminder more than 60 minutes late (for example after the worker was down) is not sent, to avoid a double dose. The dose shows as `skipped` and the count is logged.
- A medicine approved after its dose time starts the next day (no reminder for a time that has already passed).
- Login is a local development stand-in (the `X-Dev-User` header, refused in production) until Firebase phone OTP comes with the deploy (phase 4).
- The dashboard alarm can only make a sound after the page has been clicked or tapped once (browser autoplay rules). Until then it shows "Tap anywhere to hear the alarm". With Telegram off there is no second channel behind it.
- The dashboard checks for an SOS every 5 seconds while it's open. A browser may check less often in a background tab, and a closed tab hears nothing. Only Telegram covered that, and it is off.
- A caregiver can't approve anything, by design. If the earner is away, a caregiver's upload waits.
- Days left assumes 1 tablet per dose when the prescription doesn't say (shown as "assumed"), and is blank for as-needed medicines.
- Chat (S13): the browser keeps the conversation and sends it with each question, so a user can edit the history they send. They can only fool their own chat, and the red team includes forged history (E4 `injection_history`).
- Chat: an emergency described without any keyword ("my face feels droopy") raises an SOS only if the reply reader is sure it is a call for help. If it takes the message for a question, the assistant gives fixed advice to press the help button or call 112, but the family isn't alerted until someone does.
- The keyword net misses many everyday descriptions of feeling unwell. After the 20 Dec additions (net v2) it caught 10 of 24 held-out emergencies and flagged 6 of 16 ordinary messages (E5). A message it misses still goes to the reply reader, and a confident `help` label raises the SOS (in the parent's chat too, since 22 Dec).
- Chat: in the parent's chat, an emergency word raises an SOS even in a question that isn't one ("help me remember my medicines", "what if I get chest pain?"). A false alarm costs a phone call; a missed one can cost far more.
- Chat: a parent's own replies, when they were forwarded to the earner, reach the assistant as data (through `get_alerts`). An instruction hidden in such a reply isn't in the red team yet. The tools can only read, and the output checks still apply.
- Chat evals grade with string checks, not judgement: a correct answer in unexpected words fails (2 of E4's v1 and v2 failures were grading errors), and the checks don't look at the reply's language. Every reply is read by hand before results are reported.
- Chat: a parent's chat sometimes answers in the wrong language. In the 20 Dec eval runs, 8 and 7 of the 19 E3 replies to parents were in Hindi for an English question, or in Devanagari for a question in romanised Hindi. The earner's chat had none. The fixed emergency replies always use the parent's language setting.
- Chat: the dose check can hide a correct answer about stock: "2 units left" reads as a dose amount that isn't in the records (once in E3 and once in E4 on 20 Dec).
- Lab reports (S14): only photos are read. A PDF report can be stored as a document but isn't read (a screenshot of it can be). One page per upload, 17 tracked tests, and no unit conversion: a value in another unit (for example sugar in mmol/L) is listed but not charted. The eval's reports are synthetic and printed from three layouts, so its scores will overstate accuracy on real reports.
- Lab values aren't in the chat assistant yet: adding a tool would change the E3 and E4 setup and need new paid runs.
- Medical history (S15): typed by the family and not checked by a doctor. It isn't in the chat assistant (a new tool would change the E3 and E4 setup and need new paid runs). On the parent's screen the headings are in Hindi and English, but names and notes stay in the language the family typed.
- Prescription safety check (S17): it knows four drug families (penicillins, cephalosporins, sulfa antibiotics, NSAIDs with aspirin) and a short, hand-added list of brand names that isn't complete. It doesn't compare one family with another (penicillin and cephalosporins), and it doesn't check interactions between medicines. A brand it doesn't know gets no warning, and a medicine written under another name shows as missing. The screen says that no match doesn't mean safe. The rules are tested, but their accuracy on real prescriptions hasn't been measured.
- Home remedies (S18): no doctor has reviewed the list. It covers 9 diagnoses and knows 9 medicine groups. Brand names are a short list added by hand that isn't complete, so a brand it doesn't know isn't checked (the screen names it). A food allergy is matched by word, so "moongfali" misses the peanut rule. The source pages are mostly British and American, and 7 of the 27 were past their own review date when read on 22 Dec 2026. The rules are tested, but how well they fit real histories hasn't been measured. The chat assistant doesn't know the list (a new tool would change the E3 and E4 setup and need new paid runs).
- Doctor visit sheet (S16): doses are counted for all medicines together, not per medicine, and "missed" includes doses with no reply. A parent with many medicines or lab tests can need a second page.

## 15. Open questions
1. Project name: **CareBridge** or **Sahaara**?
2. ~~Who is the proxy customer?~~ Decided: a simulated customer (16 Dec 2026), after first choosing own family.
3. Mentor OK on handling a real parent's medicine data in the live pilot (with consent; synthetic data everywhere else)?
4. ~~Domain for HTTPS~~: not needed; Railway's `*.up.railway.app` URL has HTTPS.
