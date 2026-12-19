#!/usr/bin/env bash
# بيئة اختبار ثابتة: تتأكد إن Postgres شغال، وتشغّل الطلب، وتعيد محاولة
# واحدة لو القاعدة وقعت في النص (حصلت كتير في ١٦ ديسمبر ٢٠٢٦ وقطعت جولات).
set -u
PGBIN=/tmp/w_venv/lib/python3.10/site-packages/pgserver/pginstall/bin
DATA=${KEMET_TEST_PGDATA:-/tmp/pgdata6}
export KEMET_TEST_DATABASE_URL="${KEMET_TEST_DATABASE_URL:-postgresql+asyncpg://postgres@/kemet_appsurf_test?host=/tmp}"
export KEMET_DATA_KEY="${KEMET_DATA_KEY:-00}"
export PYTHONPATH=.

start_pg() {
  rm -f "$DATA/postmaster.pid" /tmp/.s.PGSQL.5432.lock
  "$PGBIN/pg_ctl" -D "$DATA" -l /tmp/pg6d.log start >/dev/null 2>&1
  for _ in 1 2 3 4 5 6 7 8 9 10; do
    "$PGBIN/pg_isready" -h /tmp -q && return 0
    sleep 1
  done
  return 1
}

OUT=$(mktemp)

run() { /tmp/w_venv/bin/python -m pytest "$@" 2>&1 | tee "$OUT"; return "${PIPESTATUS[0]}"; }

start_pg || { echo "PG_START_FAILED"; exit 2; }
run "$@"
status=$?
if [ "$status" -ne 0 ] && grep -qE "ConnectionDoesNotExistError|BrokenPipeError|No such file or directory" "$OUT"; then
  start_pg || { echo "PG_START_FAILED"; exit 2; }
  echo "RETRY_AFTER_DB_RESET"
  run "$@"
  status=$?
fi
rm -f "$OUT"
exit "$status"
