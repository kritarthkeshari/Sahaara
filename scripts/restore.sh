#!/bin/sh
# Puts a backup in the place of everything that is in the database now:
#
#     docker compose stop api worker
#     docker compose run --rm restore carebridge-2026-12-25-101500.dump
#     docker compose start api worker
#
# Save the present state first (docker compose run --rm backup), even if it looks broken.
set -eu

to=$(echo "$DATABASE_URL" | sed 's/+psycopg//')  # "+psycopg" means something to Python only
file=/backups/${1:-}
if [ ! -f "$file" ]; then
  echo "Which one? These are in backups/:"
  ls /backups
  exit 1
fi

# First read the whole file. If it's damaged, this ends here, with nothing changed. (With a
# pipe straight into psql it wouldn't: the shell doesn't notice when the first part fails.)
if ! pg_restore "$file" --no-owner --file=/tmp/restore.sql; then
  echo "This file is damaged, so nothing was changed."
  exit 1
fi

# One transaction: if anything goes wrong on the way, nothing has changed either.
export PGOPTIONS='-c client_min_messages=warning'
psql "$to" -q --single-transaction -v ON_ERROR_STOP=1 \
  -c 'DROP SCHEMA public CASCADE; CREATE SCHEMA public;' -f /tmp/restore.sql > /dev/null
echo "The database is now what it was in $1."
