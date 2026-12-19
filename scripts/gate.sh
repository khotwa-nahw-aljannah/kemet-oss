#!/usr/bin/env bash
# The KEMET gate: the whole suite in two halves on two databases.
#
# Both test databases are dropped and recreated before the run. An old database
# keeps the shape it was first built with, and that drift shows up as an
# unrelated test failing inside a half; resetting here makes the fix part of the
# run instead of something done by hand after a failure.
#
#   PYTHON=/path/to/python PGHOST=/tmp/pgdata4 ./scripts/gate.sh
set -u

PYTHON=${PYTHON:-python3}
PGHOST=${PGHOST:-/tmp/pgdata4}
PGUSER=${PGUSER:-postgres}
A_DB=${A_DB:-kemet_a_test}
B_DB=${B_DB:-kemet_b_test}
A_URL=${A_URL:-postgresql+asyncpg://$PGUSER@/$A_DB?host=$PGHOST}
B_URL=${B_URL:-postgresql+asyncpg://$PGUSER@/$B_DB?host=$PGHOST}
# Logs go to /downloads, not /tmp: a sandbox restart wipes /tmp, and the gate
# log is the evidence a batch ships with.
OUT=${OUT:-/downloads/gate-logs}
mkdir -p "$OUT"

cd "$(dirname "$0")/.." || exit 1

reset_database() {
  # Drop and recreate an empty database. The test session builds the schema.
  local db=$1
  if ! command -v psql >/dev/null 2>&1; then
    echo "psql not found: $db left as it is"
    return 0
  fi
  psql -h "$PGHOST" -U "$PGUSER" -d postgres -c \
    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname='$db'" \
    >/dev/null 2>&1
  psql -h "$PGHOST" -U "$PGUSER" -d postgres -c "DROP DATABASE IF EXISTS $db" >/dev/null || return 1
  psql -h "$PGHOST" -U "$PGUSER" -d postgres -c "CREATE DATABASE $db" >/dev/null || return 1
  echo "recreated $db"
}

reset_database "$A_DB" || exit 1
reset_database "$B_DB" || exit 1

ls tests/test_*.py | awk -F/ '{c=substr($2,6,1); if (c>="a" && c<="m") print}' > "$OUT/halfA.txt"
ls tests/test_*.py | awk -F/ '{c=substr($2,6,1); if (c>="n" && c<="z") print}' > "$OUT/halfB.txt"
HALF_A=$(tr '\n' ' ' < "$OUT/halfA.txt")
HALF_B=$(tr '\n' ' ' < "$OUT/halfB.txt")

KEMET_TEST_DATABASE_URL="$A_URL" PYTHONPATH=. $PYTHON -m pytest $HALF_A -q -p no:cacheprovider > "$OUT/gate-half-a.log" 2>&1 &
PID_A=$!
KEMET_TEST_DATABASE_URL="$B_URL" PYTHONPATH=. $PYTHON -m pytest $HALF_B -q -p no:cacheprovider > "$OUT/gate-half-b.log" 2>&1 &
PID_B=$!

STATUS=0
wait $PID_A || STATUS=1
wait $PID_B || STATUS=1

echo "half A: $(tail -1 "$OUT/gate-half-a.log")"
echo "half B: $(tail -1 "$OUT/gate-half-b.log")"
echo "logs: $OUT/gate-half-a.log $OUT/gate-half-b.log"
exit $STATUS
