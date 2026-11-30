#!/usr/bin/env bash
# ============================================================
#  IWAMIS-AI — one-time database setup on the server.
#  - starts ONLY the iwamis-db container (compose project "iwamis")
#  - creates iwamis_jkpwd (restored dump) + iwamis_state (app tables)
#  - creates roles: iwamis_ro (SELECT-only, read-only by default), iwamis_app
#  - restores the dump with --no-owner --no-privileges (never runs as its owners)
#  - grants SELECT only on Phase-1 schemas (jkpwd, actpay, public); NOT ahis*/hrms
#  - writes row counts + data-freshness to logs/
#  Refuses to run if iwamis_jkpwd already exists (no overwrite, no drop).
#  Run in the evening; container is capped at 2 CPU / 4 GB to protect SAHAYAK.
#     bash scripts/setup_db.sh
# ============================================================
set -euo pipefail
cd "$(dirname "$0")/.."
[ -f .env ] || { echo "Missing .env (copy .env.example, fill secrets)"; exit 1; }
set -a; . ./.env; set +a
: "${IWAMIS_DUMP_DIR:?}" "${IWAMIS_DUMP_FILE:?}" "${IWAMIS_RO_PASSWORD:?}" "${IWAMIS_APP_PASSWORD:?}" "${IWAMIS_PGDATA_DIR:?}"
case "$IWAMIS_PGDATA_DIR" in /home/*) ;; *) echo "[STOP] IWAMIS_PGDATA_DIR must be under /home (root disk is nearly full)"; exit 1;; esac
mkdir -p "$IWAMIS_PGDATA_DIR"
if [ -n "$(ls -A "$IWAMIS_PGDATA_DIR" 2>/dev/null)" ] && ! docker ps --format '{{.Names}}' | grep -qx iwamis-db; then
  echo "[note] $IWAMIS_PGDATA_DIR is not empty — reusing the existing IWAMIS database files"; fi
echo "Free space: $(df -h --output=avail /home | tail -1) on /home, $(df -h --output=avail / | tail -1) on /"
[ -f "$IWAMIS_DUMP_DIR/$IWAMIS_DUMP_FILE" ] || { echo "Dump not found: $IWAMIS_DUMP_DIR/$IWAMIS_DUMP_FILE"; exit 1; }
mkdir -p logs; TS=$(date +%Y%m%d_%H%M%S)
DC="docker compose -p iwamis"
PSQL="docker exec -i iwamis-db psql -U postgres -v ON_ERROR_STOP=1 -X -q"

echo "[1/6] Starting iwamis-db only ..."
$DC up -d iwamis-db
until docker exec iwamis-db pg_isready -U postgres -h 127.0.0.1 >/dev/null 2>&1; do sleep 3; done
sleep 5   # postgis image restarts once after init

if $PSQL -tAc "select 1 from pg_database where datname='iwamis_jkpwd'" | grep -q 1; then
  echo "[STOP] database iwamis_jkpwd already exists — not overwriting."; exit 1
fi

echo "[2/6] Creating roles and databases ..."
$PSQL <<SQL
DO \$\$ BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='iwamis_ro')  THEN CREATE ROLE iwamis_ro  LOGIN PASSWORD '${IWAMIS_RO_PASSWORD}'; END IF;
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='iwamis_app') THEN CREATE ROLE iwamis_app LOGIN PASSWORD '${IWAMIS_APP_PASSWORD}'; END IF;
END \$\$;
ALTER ROLE iwamis_ro SET default_transaction_read_only = on;
ALTER ROLE iwamis_ro SET statement_timeout = '15s';
CREATE DATABASE iwamis_jkpwd TEMPLATE template0 ENCODING 'UTF8';
SQL
$PSQL -tAc "select 1 from pg_database where datname='iwamis_state'" | grep -q 1 || \
  $PSQL -c "CREATE DATABASE iwamis_state OWNER iwamis_app TEMPLATE template0 ENCODING 'UTF8';"

echo "[3/6] Restoring dump (10–40 min). Log: logs/restore_$TS.log"
docker exec iwamis-db pg_restore -U postgres -h 127.0.0.1 -d iwamis_jkpwd \
  --no-owner --no-privileges --jobs 2 --verbose "/dump/$IWAMIS_DUMP_FILE" > "logs/restore_$TS.log" 2>&1 \
  || echo "  pg_restore reported errors — review logs/restore_$TS.log (extension 'already exists' warnings are harmless)"

echo "[4/6] Granting SELECT-only on Phase-1 schemas to iwamis_ro ..."
$PSQL -d iwamis_jkpwd <<'SQL'
REVOKE ALL ON DATABASE iwamis_jkpwd FROM PUBLIC;
GRANT CONNECT ON DATABASE iwamis_jkpwd TO iwamis_ro;
GRANT USAGE ON SCHEMA jkpwd, actpay, public TO iwamis_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA jkpwd, actpay TO iwamis_ro;
SQL

echo "[5/6] ANALYZE + row counts ..."
$PSQL -d iwamis_jkpwd -c "ANALYZE;"
$PSQL -d iwamis_jkpwd -At -F, -c "SELECT schemaname, relname, n_live_tup FROM pg_stat_user_tables ORDER BY schemaname, n_live_tup DESC" > "logs/rowcounts_$TS.csv"
$PSQL -d iwamis_jkpwd -At -c "select extname||' '||extversion||' '||extnamespace::regnamespace from pg_extension" > "logs/extensions_$TS.txt"

echo "[6/6] Data freshness ..."
$PSQL -d iwamis_jkpwd -At -F, > "logs/freshness_$TS.csv" <<'SQL'
SELECT 'project.created_on', max(created_on)::text FROM jkpwd.project
UNION ALL SELECT 'project.aa_approval_date', max(aa_approval_date)::text FROM jkpwd.project
UNION ALL SELECT 'tender.tender_date', max(tender_date)::text FROM jkpwd.tender
UNION ALL SELECT 'running_bill.dated', max(dated)::text FROM jkpwd.account_running_account_bill
UNION ALL SELECT 'bill_box.bill_in_date', max(bill_in_date)::text FROM jkpwd.acc_bill_box_txn
UNION ALL SELECT 'quality_control.inspection_date', max(inspection_date)::text FROM jkpwd.quality_control;
SQL
echo "DONE. Share logs/rowcounts_$TS.csv, logs/freshness_$TS.csv and the tail of logs/restore_$TS.log."
