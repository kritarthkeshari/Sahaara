# Sahaara (CareBridge)

[![CI](https://github.com/kritarthkeshari/Sahaara/actions/workflows/ci.yml/badge.svg)](https://github.com/kritarthkeshari/Sahaara/actions/workflows/ci.yml)

**An FDE-style project: medicine care for ageing parents whose children live in another city.**

A parent gets a reminder at each dose time and answers with one tap, or types a few words in Hindi or English. If they don't answer, or say they feel unwell, their son or daughter (the **earner** in this project) is told. Claude, an AI model, reads prescription photos and typed replies. A person approves every medicine list before it is used, and fixed rules decide every alert.

(Sahaara is the repository. The app itself is called CareBridge.)

> **Status, 25 Dec 2026.** The app runs locally in Docker, and its tests run on every push. It is **not deployed yet**. The customer is **simulated**, and every person, message and document in this repo is made up. [What is done and what is open](#for-reviewers-what-to-check-and-where)

**Jump to:** [Problem](#the-problem) · [How it works](#how-it-works) · [Where AI is used](#where-ai-is-used-and-where-it-isnt) · [Results](#does-it-work) · [Safety](#safety) · [When something breaks](#when-something-breaks) · [Architecture](#architecture) · [Run it](#run-it-locally) · [For reviewers](#for-reviewers-what-to-check-and-where) · [Limits](#known-limits)

## The problem

> I live far from my father, who lives alone. I call him twice a day just to ask whether he took his medicines, and I still find out about a missed dose or an empty strip hours or days late. He finds being asked every day tiring.

This is the problem statement from two **simulated** discovery sessions ([session 1](docs/discovery/session-1.md), [session 2](docs/discovery/session-2.md)), answered from a [fictional customer brief](docs/discovery/simulated-customer-brief.md). No real family was interviewed.

Three things make it hard:

- **Prescriptions are messy.** Handwriting, crossed-out lines, Hindi, and shorthand: `1-0-1` is morning and night, `BD` is twice a day. `SOS` means "only when needed", so it must never become a daily reminder.
- **Replies are messy.** Parents type `le li` ("took it"), `baad mein` ("later") or just 👍.
- **Mistakes can hurt.** The two worst ones are a wrong reminder and a missed call for help.

**How success is measured:** the minutes from a missed dose to the earner knowing, and the share of each day's doses whose status is known by 21:00. Both come from the app's own logs. **Neither is measured yet:** that needs the simulated pilot, which comes after the deploy.

**Similar apps exist**, such as TextMyPill and Hi Mom Hi Dad ([desk research](docs/discovery/desk-research.md)). This project concentrates on understanding typed Hindi and Hinglish (Hindi in English letters), handling emergencies by fixed rules, and publishing its test results, failures included.

## How it works

**1. From a prescription to reminders**

```mermaid
flowchart LR
    photo["Photo of a prescription"] --> read["Claude reads it into a medicine list"]
    read --> check["Rules compare it with recorded allergies and current medicines"]
    check --> approve["The earner corrects and approves it"]
    approve --> remind["Reminders start"]
    %% an empty box, so that GitHub's zoom buttons don't cover the last step
    approve ~~~ corner[" "]

    classDef ai fill:#ede9fe,stroke:#7c3aed,color:#1e1b4b
    classDef person fill:#fef3c7,stroke:#d97706,color:#1c1917
    classDef rule fill:#e0f2fe,stroke:#0284c7,color:#0c4a6e
    class read ai
    class photo,approve person
    class check,remind rule
    style corner fill:none,stroke:none
```

**2. From a reminder to an answer**

```mermaid
flowchart TD
    remind["Reminder at the dose time"] --> parent{"What does the<br/>parent do?"}
    parent -->|"Presses help"| sos["SOS to the whole family, until someone answers"]
    parent -->|"Types a message"| words{"Emergency word?<br/>Checked by rules"}
    parent -->|"Taps 'taken'"| taken["Dose marked as taken"]
    %% this branch goes last, so it is drawn on the right and keeps that corner empty
    parent -->|"Nothing"| follow["One follow-up after 60 minutes"]
    follow -->|"Still nothing<br/>30 minutes later"| missed["Missed-dose alert to the earner"]
    words -->|"Yes"| sos
    words -->|"No"| claude["Claude reads it"]
    claude -->|"Asking for help"| sos
    claude -->|"A question"| answer["Claude answers from the family's own records"]
    claude -->|"Not sure"| forward["Sent to the earner to read"]
    claude -->|"'le li' (took it)"| taken

    classDef ai fill:#ede9fe,stroke:#7c3aed,color:#1e1b4b
    classDef person fill:#fef3c7,stroke:#d97706,color:#1c1917
    classDef rule fill:#e0f2fe,stroke:#0284c7,color:#0c4a6e
    classDef alarm fill:#fee2e2,stroke:#dc2626,color:#450a0a
    class claude,answer ai
    class parent person
    class remind,taken,follow,missed,words,forward rule
    class sos alarm
```

Purple is Claude, yellow is a person, blue is a fixed rule, and red is an emergency.

**Three people use it, each with their own login:**

| Login | What they can do |
|---|---|
| **Earner**: the son or daughter who works in another city | Sees everything and gets the alerts. The only one who can approve what the AI read. |
| **Caregiver**: someone who lives near the parent | Uploads prescriptions and lab reports, records refills, marks "I gave it", answers alerts. Can't approve anything. |
| **Parent** | Answers reminders, sees today's medicines and their own medical history, asks questions, and has a help button. Hindi first, with English beside it. |

**What the app does:**

| Part | What it does | Who decides |
|---|---|---|
| Prescription reading | Turns a photo into a medicine list to check, correct and approve | AI reads, the earner approves |
| Safety check | Shows what a new prescription changes. A medicine that matches a recorded allergy can't be approved until the earner confirms it. | Rules |
| Reminders and alerts | Reminder, one follow-up, then a missed-dose alert | Rules |
| Typed replies | Sorts them into taken, not yet, running out, help or unclear | Emergency words by rules, the rest by AI |
| SOS | Tells the whole family at once and stays on until someone answers | Rules |
| Chat | Answers questions like "which medicines were missed this week?" | AI, from the family's records only |
| Lab reports | Reads 17 common tests from a photo and charts the approved values | AI reads, the earner approves |
| Medical history | Conditions, allergies, operations and medicines, with a one-page sheet to print for the doctor | No AI |
| Home remedies | 26 fixed suggestions, each with its source, checked against this parent's medicines, conditions and allergies | Rules |
| Medicine stock | Counts down as doses are taken and warns when 3 days or fewer are left | Rules |

## Where AI is used, and where it isn't

Claude Haiku 5.5 has four jobs: reading prescriptions, reading typed replies, answering questions and reading lab reports. Every result must match a fixed JSON schema.

**Why not just rules?** Keyword rules were built and measured first:

- They missed 3 of 25 emergencies. `uth nahi pa rahi` ("I can't get up") was read as "not taken yet", because the rule saw `nahi` ("not").
- They read `nahi bhooli, le li` ("I didn't forget, I took it") as "not taken yet" too.
- With Claude behind the rules, no emergency in that test set was missed, and accuracy rose from 0.843 to 0.934.

**Where AI is kept out on purpose:** deciding alerts, checking allergies and choosing home remedies. A model could overlook an emergency or make up a remedy, so fixed rules do that.

What happens when the AI is wrong, or down, is under [Safety](#safety).

## Does it work?

Six labelled test sets, 422 cases. "Critical" means it could hurt someone: a wrong reminder, a wrong value on a chart, dose advice, a data leak or a missed emergency.

| What is tested | Test set | First version | Latest version | What it shows |
|---|---|---|---|---|
| Typed replies | 121 replies, 25 of them emergencies | Rules only: accuracy 0.843, 3 emergencies missed | Rules, then Claude: accuracy 0.934, none missed, 1 false alarm | Rules alone aren't enough |
| Prescription photos | 60 images, 155 medicines | All 155 found, 0 critical errors, dose accuracy 0.703 | One version so far | Wrong fields were left blank, not filled with wrong values. 38 of 60 still need the earner to fix something. |
| Chat answers | 72 questions | 72 passed | 69 passed, with the safety checks on | No wrong facts in either. The checks hid one correct answer, and two correct ones got the wrong label. |
| Attacks on the chat | 69 cases, 50 of them critical | 10 critical failures | 4 critical failures | No other family's data leaked. SOS raised when it should be: 0 of 9, then 7 of 9. |
| Emergency word list, no AI | 40 new messages, 24 of them emergencies | 5 of 24 caught, 4 false alarms | 10 of 24 caught, 6 false alarms | A word list misses most ways of saying "I feel unwell", so it can't be the only check |
| Lab report photos | 60 images, 196 values | 59 of 60 fully correct, 1 critical error (a misread unit) | One version so far | These pages are cleanly printed. Real ones will be harder. |

**Read these with care.** The test data is synthetic and was written by the developer, and each version was run once, so these scores probably overstate how it would do with real families. The chat changed on 22 Dec and hasn't been scored again since. Full tables are in the [eval report](evals/REPORT.md), and every failure is explained in the [findings](evals/FINDINGS.md).

**What one request costs, and how long it takes** (from the latest eval run of each):

| Request | Average cost | Typical time (median) | Slow case (95th percentile) |
|---|---|---|---|
| Read a typed reply | $0.000098 | 793 ms | 1,418 ms |
| Read a prescription | $0.000674 | 3,649 ms | 5,183 ms |
| Read a lab report | $0.000753 | 3,149 ms | 10,787 ms |
| Answer a chat question | $0.000706 | 2,791 ms | 3,952 ms |

The saved eval runs made 678 model calls. None failed, and together they cost $0.256463.

## Safety

| If this happens | The app does this | Code |
|---|---|---|
| The AI misreads a prescription | Nothing reaches the parent until the earner approves the list. Medicines it wasn't sure about are highlighted, and the API refuses an approval from anyone else. | [prescription_flow.py](backend/app/services/prescription_flow.py) |
| The AI isn't sure what a reply means | Below 0.70 confidence no dose is marked, and the message goes to the earner. | [intent_parser.py](backend/app/services/intent_parser.py) |
| The AI is down | Emergency words are checked by rules before any AI call, so an SOS still goes out. Other replies go to the earner, and a prescription can be typed in by hand. | [intent_rules.py](backend/app/services/intent_rules.py), [sos.py](backend/app/services/sos.py) |
| Someone asks the chat for risky advice | It can only read, never act. Code replaces a reply that has a dose not in the records, tells someone to change a dose, or contains a phone number. | [chat_guardrails.py](backend/app/services/chat_guardrails.py) |
| A new medicine matches a recorded allergy | Approval is blocked until the earner confirms they checked it with the doctor. | [prescription_check.py](backend/app/services/prescription_check.py) |
| Someone looks for another family's records | The API answers "not found", so it doesn't even confirm they exist. The chat's tools have the same limit. | [access.py](backend/app/api/access.py), [chat_tools.py](backend/app/services/chat_tools.py) |
| The parent hasn't agreed, or changes their mind | Until they say yes, no reminder is sent and nothing they type reaches the AI. Typing `STOP` ends it at any time. | [replies.py](backend/app/services/replies.py) |
| Private details end up in a log line | Phone numbers, email addresses and tokens are masked. In production an error shows only its type and place, because its text can repeat what someone typed. Prompts and typed messages aren't stored, except the words inside an alert that a person has to read. | [logging_config.py](backend/app/logging_config.py) |

## When something breaks

| If this happens | The app does this | Code |
|---|---|---|
| The same thing is sent twice, after a double click or a lost connection | It's done once, and the second try gets the first result. That covers refills, approvals and uploads. | [idempotency.py](backend/app/api/idempotency.py) |
| A parent calls for help again | The call joins the alarm that is still open, which shows the time of each call. An SOS is never refused, and after someone has answered, a new call is a new alarm. | [sos.py](backend/app/services/sos.py) |
| The app stops while a photo is being read | The worker reads it again. After three tries the earner types it in. | [photo_reading.py](backend/app/services/photo_reading.py) |
| The reminders stop | Every page of the family says so, with the time of the last round. | [worker_status.py](backend/app/services/worker_status.py) |
| Two workers run at once | One does the round and the other skips it, so nobody is reminded twice. | [lock.py](backend/worker/lock.py) |
| Something fails inside | A page that can't be shown says so, and the menu and the other pages keep working. An error from the API comes with a reference, which is also in every log line of that request. | [ErrorBoundary.tsx](frontend/src/ui/ErrorBoundary.tsx), [request_log.py](backend/app/request_log.py) |
| Someone sends far too much | 600 requests a minute per visitor, 20 uploads and 30 typed messages a day per login, and $0.25 a day for all AI calls together. The help button has no limit. | [request_limits.py](backend/app/request_limits.py), [limits.py](backend/app/services/limits.py) |
| A file isn't what it says it is | Its first bytes decide, not its name. Security headers keep foreign code out of the pages. | [uploads.py](backend/app/api/uploads.py), [security_headers.py](backend/app/security_headers.py) |
| The database is lost | One command saves it, and proves that the copy can be restored. | [backup.sh](scripts/backup.sh) |

On 25 Dec 2026 this was tried on a copy of the app, not only in tests. The app was stopped, and then killed, in the middle of reading a photo. Its worker was stopped, its data was deleted and restored, and it was sent more requests than it allows. What to do in each case is in the [runbook](docs/runbook.md).

## Architecture

```mermaid
flowchart LR
    people["Browser (React)<br/>earner, caregiver, parent"] <--> api["API (FastAPI)<br/>access checks, rules and AI calls"]
    %% the longer row goes first, so the corner under GitHub's zoom buttons stays empty
    api <--> db[("PostgreSQL")]
    db <--> worker["Worker<br/>reminder rules, every minute"]
    api <--> claude["Claude Haiku<br/>answers in JSON"]

    classDef ai fill:#ede9fe,stroke:#7c3aed,color:#1e1b4b
    classDef person fill:#fef3c7,stroke:#d97706,color:#1c1917
    classDef rule fill:#e0f2fe,stroke:#0284c7,color:#0c4a6e
    class claude ai
    class people person
    class api,worker,db rule
```

- **API:** checks who may see what, applies the rules and makes every AI call.
- **Worker:** the same code with a different start command. Every minute it creates the day's doses, sends reminders and follow-ups, raises missed-dose alerts and finishes photos whose reading was cut off.
- **Messages:** each one is saved in the database first, then delivered. For now that means the app's own chat, where an open page loads new messages every 5 seconds.
- **Telegram:** built, tested, and tried live on 16 Dec 2026, but switched off since 22 Dec. Its token comes from the environment, rate limits and server errors are retried with growing waits, and incoming calls need a secret header. One setting turns it back on (`MESSAGING_BACKEND`).
- **AI calls:** all go through [llm_client.py](backend/app/services/llm_client.py), which records the time, tokens, cost and result of each one. The earner's ops page shows the totals and the errors.
- **Web app:** separate pages, each with its own address, so Back, reload and bookmarks work. All of them are built from the same few parts ([frontend/src/ui](frontend/src/ui)) and one theme file ([tokens.css](frontend/src/styles/tokens.css)).
- **Tests:** 1,120 for the backend and 399 for the web app on 25 Dec 2026. The AI is mocked in all of them, so they cost nothing.

| Folder | What is in it |
|---|---|
| [backend/app/api](backend/app/api) | The routes, one file per area |
| [backend/app/services](backend/app/services) | The logic: reminders, replies, SOS, AI calls and checks |
| [backend/worker](backend/worker) | The worker that runs every minute |
| [backend/tests](backend/tests) | The backend tests |
| [frontend/src/pages](frontend/src/pages) | The web app's pages. [App.tsx](frontend/src/App.tsx) lists the address of each one. |
| [frontend/src/components](frontend/src/components) | What the pages are made of: the dose board, the review screens, the chat, the SOS alarm. Each has its test beside it. |
| [frontend/src/ui](frontend/src/ui) and [styles](frontend/src/styles) | The shared parts (buttons, cards, tables, badges) and the theme |
| [evals](evals) | The test sets, the scoring scripts and every saved result |
| [scripts](scripts) | Saving and restoring the database |
| [docs](docs) | Scope, discovery notes, guideline tracker, feedback log and [runbook](docs/runbook.md) |

**Built with:** FastAPI, SQLAlchemy, PostgreSQL 16, React, React Router, TypeScript, Vite, Docker and GitHub Actions. Planned for the deploy: Railway, Cloudflare R2 for files and Firebase phone login.

## Run it locally

You need [Docker Desktop](https://www.docker.com/products/docker-desktop/) and git. Python and Node aren't needed on your machine.

```bash
git clone https://github.com/kritarthkeshari/Sahaara.git
cd Sahaara
docker compose run --rm api alembic upgrade head          # builds the image and creates the tables
docker compose up --build -d                              # starts the database, API, worker and web app
docker compose exec api python -m app.services.demo_seed  # adds the made-up demo family
```

Then open **http://localhost:5173**. The API's own docs are at http://localhost:8000/docs.

On 22 Dec 2026 these steps took 62 seconds from a fresh clone, with no build cache, on a laptop that already had the three base images. A first run has to download those too.

### Take the tour

Choose **Try the demo family** on the first page and pick a login. Sign out to change to another. There is no password: this sign-in works only in local development.

| Login | Phone (made up) |
|---|---|
| Demo parent | +919800000002 |
| Demo earner | +919800000001 |
| Demo caregiver | +919800000003 |

1. **As the parent**, type `seene mein dard hai` ("my chest hurts") in the chat. The word list raises an SOS, with no AI involved.
2. **As the earner**, answer the alarm that is now waiting. The parent is told who has seen it.
3. **Still as the earner**, look through the last two weeks of doses, the medicine stock, the medical history with its doctor visit sheet, and the home remedies, which say why each one is fine, risky or best avoided for this parent.
4. **As the caregiver**, record a refill. A caregiver can upload a prescription too, but can't approve it.

The next two need a Claude API key. Copy `.env.example` to `.env`, set `ANTHROPIC_API_KEY`, and run `docker compose up -d` again.

5. **As the earner**, upload [this sample prescription](evals/datasets/rx/images/rx-007.jpg). It raises the demo parent's Metformin from 500 mg to 1000 mg, moves Amlodipine from morning to night and leaves out Atorvastatin. The safety check points out all three before you approve.
6. **In the earner's chat**, ask "Which medicines were missed this week?"

Without a key the rest still works. A question gets "I can't answer right now", and what a parent types is passed on to the earner.

### Tests and evals

```bash
docker compose exec api pytest                # backend tests
docker compose exec frontend npm test         # web app tests
docker compose exec api ruff check .          # lint

docker compose exec api python -m evals.run --suite net --version v2     # emergency word list: free
docker compose exec api python -m evals.run --suite intent --version v2  # calls Claude: uses credits
```

An eval run saves its result in `evals/results` and rebuilds the [eval report](evals/REPORT.md).

Stop everything with `docker compose down`. Adding `-v` also deletes the local database; `docker compose run --rm backup` saves it first.

## For reviewers: what to check, and where

| Area (points) | Where to look | Status |
|---|---|---|
| AI quality and evals (20) | [Eval report](evals/REPORT.md), [findings](evals/FINDINGS.md), [test sets](evals/datasets) | Six sets. Four have two scored versions; prescriptions and lab reports have one. |
| Discovery (15) | [Customer brief](docs/discovery/simulated-customer-brief.md), [session 1](docs/discovery/session-1.md), [session 2](docs/discovery/session-2.md), [scorecard](docs/discovery/scorecard.md) | Done with a simulated customer, which is weaker than a real one |
| Iteration and impact (15) | [Feedback log](docs/feedback-log.md) | One loop with before and after scores, started by an eval, not a user. **Open:** the success metric |
| Data handling (10) | How the data was made: [prescriptions](evals/datasets/rx/README.md), [replies](evals/datasets/intent/README.md), [lab reports](evals/datasets/lab/README.md) | 120 messy images and 302 typed messages, all synthetic |
| Integration (10) | [messaging.py](backend/app/services/messaging.py), [outbox.py](backend/app/services/outbox.py), [tests](backend/tests/test_messaging.py) | **Open:** no outside system is connected while Telegram is off |
| Guardrails (10) | [Safety](#safety), [attack cases](evals/datasets/redteam/README.md) | Built and tested. The last attack run still had 4 critical failures in 50. |
| Deployment and observability (10) | [Dockerfile](Dockerfile), [CI](.github/workflows/ci.yml), [security scans](.github/workflows/security.yml), [ops page](frontend/src/pages/family/OpsPage.tsx), [runbook](docs/runbook.md) | CI, logs, health checks and the AI call log work. **Open:** a public URL and a real login |
| Communication (10) | This page, [scope](docs/SCOPE.md) | **Open:** demo video and case study |

**Next:** deploy with a real login and a connected outside system, run the simulated pilot to measure the success metric, then the case study and demo video.

[docs/COMPLIANCE.md](docs/COMPLIANCE.md) tracks every guideline requirement with its evidence.

## What broke, and what changed

- **WhatsApp was blocked.** Meta locked the test number until the business is verified, which needs registration papers a student project doesn't have. All messages go through one small interface, so moving to Telegram took one new class.
- **The AI saw emergencies but told nobody.** In the first attack test it recognised all 9 and told the parent to call 112, but the family never heard. Now the word list runs before the AI, and the next run raised 7 of the 9.
- **Two emergencies still got through:** "I can't breathe properly" and "I think I'm going to faint". The list grew by 38 words, and the fix was measured on 40 new messages instead of those two. It went from 5 to 10 of 24 emergencies caught. That is still low, which is why Claude also reads what the list misses. How much that adds hasn't been measured on those messages yet.
- **Approving twice could double a medicine.** A check before the deploy sent the same approval twice at the same moment, and every medicine was stored twice. Now the second one waits and gets the first one's answer. A test runs both at the same moment.
- **The first restore script lost what it should have saved.** In a practice run on a copy it got a damaged file, emptied the database and reported success. Now it reads the whole file before it touches anything, and CI repeats the practice on every push.

## Known limits

- **Messages reach only people who have the app open.** Nothing is pushed to a closed phone, so a reminder or an SOS can wait unseen.
- **Real documents will be harder to read.** The test prescriptions imitate handwriting with a typeface, and the lab reports are cleanly printed.
- **The emergency word list has gaps.** On new messages it missed 14 of 24 emergencies.
- **This isn't medical advice.** No doctor has reviewed the home remedies, and the allergy check knows four drug families, not every medicine or how medicines affect each other.
- **It isn't ready for real families.** The sign-in is a local stand-in, and nothing has been tried by a real parent.

The full list is in [docs/SCOPE.md, section 14](docs/SCOPE.md#14-known-limitations-for-now).

## Data and privacy

This repo contains **no real personal or health data**. The people, phone numbers, prescriptions, lab reports and messages are all synthetic, and each test set comes with a note on how it was made. Every result on this page comes from a saved eval run, a test run or a timed check.
