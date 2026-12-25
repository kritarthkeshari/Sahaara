#!/bin/sh
# Saves the whole database as one file in backups/, and proves that it can be restored:
#
#     docker compose run --rm backup
#
# The proof: the file is restored into a new, empty database on this computer, and every
# table there must have as many rows as the original. Only then is the file kept.
#
# The files hold health records. git ignores backups/, and they belong nowhere else either.
# The photos aren't in them: those are files of their own (docs/runbook.md).
set -eu

from=$(echo "$DATABASE_URL" | sed 's/+psycopg//')  # "+psycopg" means something to Python only
here=postgresql://carebridge:carebridge@db:5432    # the local server, for the proof
new=/backups/unproven.part

# The name of every table and its number of rows. The query writes one count per table, and
# \gexec runs them. Two tables change every minute by themselves, so they'd never match.
count_rows() {
  psql "$1" -qAt -v ON_ERROR_STOP=1 <<'SQL'
SELECT format('SELECT %L, count(*) FROM %I', tablename, tablename)
FROM pg_tables
WHERE schemaname = 'public' AND tablename NOT IN ('request_counts', 'worker_status')
ORDER BY tablename \gexec
SQL
}

clean_up() {
  rm -f "$new"
  psql "$here/postgres" -qc 'SET client_min_messages = error' -c 'DROP DATABASE IF EXISTS proof'
}
trap clean_up EXIT  # however this ends
clean_up

pg_dump "$from" --format=custom --no-owner --file="$new"
count_rows "$from" > /tmp/original
if [ ! -s /tmp/original ]; then
  echo "There are no tables in this database, so there's nothing to save."
  exit 1
fi

psql "$here/postgres" -qc 'CREATE DATABASE proof'
pg_restore "$new" --no-owner --exit-on-error --dbname="$here/proof"
count_rows "$here/proof" > /tmp/restored
if ! diff /tmp/original /tmp/restored; then
  echo "The restored copy has other numbers of rows (see above), so it isn't kept."
  echo "If someone used the app in these seconds, that's why: run this again."
  exit 1
fi

file=carebridge-$(date -u +%Y-%m-%d-%H%M%S).dump
mv "$new" "/backups/$file"
echo "Saved backups/$file ($(du -k "/backups/$file" | cut -f1) KB)."
echo "Restored it to check: $(wc -l < /tmp/restored) tables, all with the same rows."
