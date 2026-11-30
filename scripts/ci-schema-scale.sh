#!/usr/bin/env bash
# Benchmark actual migrations on the disposable Postgres service in this workflow.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted ]] || exit 1
: "${BENCH_CONTAINER:?Set this to the disposable workflow service container ID}"
pg=(docker exec -i "$BENCH_CONTAINER")
sql=(psql -X -q -v ON_ERROR_STOP=1 -U postgres)
db=("${pg[@]}" "${sql[@]}" -d schema_bench)
"${db[@]}" -c "SELECT current_database()" >/dev/null
available=$(docker exec "$BENCH_CONTAINER" df -Pk /var/lib/postgresql/data | awk 'NR == 2 {print $4}')
((available >= 12 * 1024 * 1024)) || { echo 'Less than 12 GiB available' >&2; exit 1; }
migrations=$(find backend/src/main/resources/db/migration -maxdepth 1 -type f -name 'V*__*.sql' | sort -V)
[[ -n "$migrations" ]] || { echo 'No migrations found' >&2; exit 1; }
# Use native PostgreSQL dump/restore phases to build the synthetic read workload.
# Restore the real constraints and indexes before timing the query.
"${pg[@]}" createdb -U postgres migrated_template
while IFS= read -r migration; do
  "${pg[@]}" "${sql[@]}" -d migrated_template < "$migration"
done <<< "$migrations"
"${pg[@]}" pg_dump -U postgres -Fc -f /tmp/benchmark-template.dump migrated_template
restore=(-U postgres --exit-on-error -d schema_bench /tmp/benchmark-template.dump)
"${pg[@]}" pg_restore --section=pre-data "${restore[@]}"
"${pg[@]}" pg_restore --section=data "${restore[@]}"

"${db[@]}" <<'SQL'
SET statement_timeout = '25min';
INSERT INTO app_v1.users(id,email_normalized,idp_subject)
SELECT md5('owner-'||i)::uuid, i||'@example.invalid', 'test:'||i FROM generate_series(1,10000) i;
-- Batch the fixture inserts to limit the size of each transaction.
CREATE PROCEDURE seed_bench() LANGUAGE plpgsql AS $$
BEGIN
  FOR batch IN 0..99 LOOP
    INSERT INTO app_v1.scans(id,owner_id,kind,state,idempotency_key,request_hmac,deadline_at,created_at)
    SELECT md5('scan-'||i)::uuid, md5('owner-'||(1+i%10000))::uuid, 'TEXT','QUEUED',
           'benchmark-'||lpad(i::text,10,'0'), repeat('a',64),
           timestamptz '2026-01-01 UTC'+i*interval '1 second'+interval '1 hour',
           timestamptz '2026-01-01 UTC'+i*interval '1 second'
    FROM generate_series(batch*100000+1,(batch+1)*100000) i;
    COMMIT;
    IF (batch+1)%10=0 THEN
      RAISE NOTICE 'Loaded % scan rows', (batch+1)*100000;
    END IF;
  END LOOP;
END
$$;
\timing on
CALL seed_bench();
DROP PROCEDURE seed_bench();
SQL

time "${pg[@]}" pg_restore --section=post-data --jobs=2 "${restore[@]}"
"${db[@]}" <<'SQL'
\timing on
ANALYZE app_v1.scans;
DO $$
BEGIN
  IF (SELECT count(*) FROM app_v1.scans) <> 10000000 THEN
    RAISE EXCEPTION 'Expected ten million scan rows';
  END IF;
END
$$;
SELECT count(*) AS rows, pg_total_relation_size('app_v1.scans') AS table_and_index_bytes FROM app_v1.scans;
EXPLAIN (ANALYZE, BUFFERS) SELECT id,created_at FROM app_v1.scans WHERE owner_id=md5('owner-42')::uuid AND deleted_at IS NULL
ORDER BY created_at DESC,id DESC LIMIT 20;
SQL
