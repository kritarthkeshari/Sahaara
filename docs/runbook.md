# Runbook

How to see whether CareBridge is working, what to do when it isn't, and how to save, restore, release and roll back.

> **The app isn't deployed yet** (25 Dec 2026). Everything here has been tried locally, except where it says *production*. [The last section](#to-fill-in-at-deployment) lists what the deployment still has to fill in.

## What runs

| Part | What it does | If it stops |
|---|---|---|
| **api** | Answers the web app, and serves it in production | Nobody can open the app |
| **worker** | Once a minute: sends due reminders, marks unanswered doses, finishes photos whose reading was cut off | No reminders. Every page of the family says so |
| **db** | PostgreSQL 16: everything except the photos | Both of the above stop |
| **files** | The uploaded photos and documents. Locally the folder `backend/uploads` | Photos can't be opened or read |

The api and the worker are the same image with a different command.

## Is it working?

| Look at | Good | Bad |
|---|---|---|
| `/api/v1/health` | 200, `"status":"ok"` | 503: the API can't reach the database |
| `/api/v1/health/worker` | 200, with the time of the last round | 503: no round for more than 3 minutes, so no reminders |
| `docker compose ps` | db and worker "healthy" | "unhealthy" |
| The **Ops** page (the earner's login) | Worker "Running", no failed requests | Which address fails or is slow, what the AI has cost today |

*Production:* the [Uptime workflow](../.github/workflows/uptime.yml) asks both health addresses every 15 minutes, and GitHub emails the owner of the repository when one fails.

## Find an error

When something breaks, the app shows a reference: "Something went wrong on our side. Please try again. (reference 3f9a1c0b7d42)". Every log line of that request has it.

```bash
docker compose logs api worker --no-log-prefix | grep 3f9a1c0b7d42
```

In PowerShell, end it with `| Select-String 3f9a1c0b7d42` instead.

*Production:* search the logs for the reference, or `@level:error`. An error shows only its type and the lines of our code it went through, never its text, because that can repeat what someone typed. Phone numbers, emails and tokens are masked everywhere. To see an error in full, repeat it locally with made-up data.

## When something is wrong

| What you see | Why | What to do |
|---|---|---|
| "Reminders have stopped" on the family's pages | The worker isn't doing its rounds | `docker compose logs worker --tail 50`, then `docker compose restart worker`. Reminders less than 60 minutes late still go out. Later ones don't, because a late reminder could lead to a double dose: phone the parent |
| The Ops page names a step under "steps that failed in it" | One step of the round broke. The others still run | Search the logs for the step's name |
| A photo stays on "Reading…" | The API was restarted in the middle | Nothing. The worker reads it again after 5 minutes. After 3 tries it says "Couldn't read: type it in" |
| "I can't answer right now" in the chat | Claude didn't answer | Ops, "AI calls by result". `api_error`: is the key valid, is there credit? The rest of the app works without it |
| "I can't answer any more questions today" | The day's AI budget is used up (`over_budget` on the Ops page) | Wait until midnight in India, or raise `LLM_DAILY_BUDGET_USD` |
| "Too many requests at once" | One visitor sent more than 600 requests in a minute | Usually a script. If it's a real family, raise `REQUESTS_PER_MINUTE`. The help button always gets through |
| "That's 20 uploads today" | The login's daily limit | Wait, or raise `UPLOAD_DAILY_LIMIT` |
| Errors on every page, health says 503 | The database is down | `docker compose logs db --tail 50`, `docker compose restart db`. The API and the worker reconnect by themselves |
| "No connection: an SOS can't ring here" | That phone or computer is offline | Phone the parent. The alarm rings as soon as the page is back online, and an SOS stays open until someone answers |
| The Security check fails on GitHub | See the name of the job | **No keys in the code:** cancel that key first, then remove it. **No hidden code:** start nothing (no npm, no Docker) and read the line it names. **No packages with known holes:** [update the package](#update-the-packages) |

## Save and restore the database

```bash
docker compose run --rm backup
```

This writes `backups/carebridge-<date>.dump`, restores it into an empty database to prove it works, and compares the number of rows in every table (except two that change every minute). A file that fails the proof isn't kept.

To put a backup in the place of what is there now, **save the present state first**, then:

```bash
docker compose stop api worker
docker compose run --rm restore carebridge-2026-12-25-074854.dump
docker compose start api worker
```

It either replaces everything or, if the file is damaged, changes nothing.

- **The files hold health records.** `backups/` is ignored by git. Don't send the files to anyone or put them in a shared folder.
- **Photos aren't in them.** They're separate files.
- *Production:* set `DATABASE_URL` to the database's public address before the same commands. Railway's own daily backups have to be switched on once, by hand; it keeps each for 6 days.

**Practice restore, 25 Dec 2026** (local, made-up data, 19 tables, 120 KB): saving and proving took 4.4 seconds. In a separate database the families and logins were deleted, with everything that belongs to them, and came back with the same numbers of doses, medicines and logins. The whole app was then tried on a restored copy. Three damaged copies of the file were refused with nothing changed. The first try had failed this last test: the script emptied the database and reported success. CI now repeats the whole practice on every push.

## Release and roll back

1. A push to `main` starts CI (tests, the production image, backup and restore) and the Security scans.
2. *Production:* only when all of them are green does Railway build the image, run `alembic upgrade head` and start the new version. If the new version doesn't answer `/api/v1/health`, the old one stays.
3. `/api/v1/health` shows the commit that is running (`release`).

**To roll back** (*production*): open the previous deployment in Railway and choose Rollback. That changes the code, not the database, so there is one rule for every migration: **it only adds.** What the code no longer needs is removed one release later. That way the previous version always works with the newer database.

If the migration itself has to go, save the database, then run `alembic downgrade -1`. It deletes what that migration added, with the data in it. A test undoes and repeats every migration on each push.

## Update the packages

Every version is exact, so a build next month is the one that was tested: `backend/versions.txt`, `frontend/package-lock.json`, and the image names in `Dockerfile` and `docker-compose.yml`.

**Python:** this installs the newest versions that `requirements.txt` allows and prints them. Put the list under the comment in `backend/versions.txt`.

```bash
docker run --rm -v ./backend:/b -w /b python:3.12.16-slim sh -c "sed '/^-/d' requirements.txt requirements-dev.txt > /tmp/all.txt && pip install -q -r /tmp/all.txt && pip freeze"
```

**JavaScript:** `docker compose exec frontend npm update`

Then `docker compose up --build -d` and run all tests. The evals too if `anthropic` changed.

## Settings

They come from environment variables: locally from `.env`, in production from Railway's service variables. The full list, with the reasons, is in [config.py](../backend/app/config.py).

| Setting | Default | |
|---|---|---|
| `ANTHROPIC_API_KEY` | none | **Secret.** Without it the AI features are off and everything else works |
| `DATABASE_URL` | the local database | **Secret** in production |
| `APP_ENV` | `development` | Anything else counts as production: no API docs, JSON logs, no sign-in by phone number alone |
| `LLM_DAILY_BUDGET_USD` | 0.25 | For all AI calls of a day together |
| `CHAT_DAILY_LIMIT` | 30 | Typed messages per login and day |
| `UPLOAD_DAILY_LIMIT` | 20 | Photos and documents per login and day |
| `REQUESTS_PER_MINUTE` | 600 | Per visitor |

**If a key has leaked:** cancel it where it was made (for Claude, the Anthropic Console) and make a new one there. Set the new one and restart the api and the worker. Deleting it from the code isn't enough: git keeps every old version.

## To fill in at deployment

- [ ] The live address, here and as the `APP_URL` variable on GitHub, which switches the Uptime check on
- [ ] Health checks: `/api/v1/health` for the api, the command `python -m worker.healthcheck` for the worker, so a stuck one is restarted
- [ ] `alembic upgrade head` as the pre-deploy command, "Wait for CI" switched on, and at least 30 seconds between the stop signal and the end (`RAILWAY_DEPLOYMENT_DRAINING_SECONDS`)
- [ ] Daily backups switched on, and one of them restored into a new service as practice
- [ ] Check that a made-up `X-Real-IP` header can't get around the request limit
- [ ] A spending limit in the Anthropic Console, as a second brake behind our own
- [ ] Try each row of "Is it working?" on the live app

## Known limits

- **The only alarm for us is an email from GitHub**, up to 15 minutes late or more when GitHub is busy. Nobody is on call.
- **One api and one worker.** A second worker does no harm (it waits for its turn), but the request limit counts in the memory of one api.
- **A backup is at most a day old**, so up to a day of answers and changes can be lost. The photos have no backup.
- What the product itself can't do is in [SCOPE.md, section 14](SCOPE.md#14-known-limitations-for-now).
