#!/usr/bin/env bash
# Initialize ACIP database via SQL scripts + Alembic seeds (avoids slow/hanging create_all).
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SA_PASSWORD="${MSSQL_SA_PASSWORD:-YourStrong!Passw0rd}"
SCHEMA_DIR="$ROOT_DIR/docs/database/schema"

echo "[init-db] Recreating acip database..."
docker exec acip-sqlserver /opt/mssql-tools18/bin/sqlcmd -S localhost -U sa -P "$SA_PASSWORD" -C \
  -Q "IF EXISTS (SELECT 1 FROM sys.databases WHERE name = 'acip') ALTER DATABASE acip SET SINGLE_USER WITH ROLLBACK IMMEDIATE; DROP DATABASE IF EXISTS acip; CREATE DATABASE acip;"

for script in 001_lookup_and_security_tables.sql 002_core_tables.sql; do
  echo "[init-db] Applying $script..."
  docker cp "$SCHEMA_DIR/$script" acip-sqlserver:/tmp/acip.sql
  docker exec acip-sqlserver /opt/mssql-tools18/bin/sqlcmd -S localhost -U sa -P "$SA_PASSWORD" -C -d acip -i /tmp/acip.sql
done

echo "[init-db] Stamping Alembic at 0002 and running seed migrations..."
docker exec acip-api alembic stamp 0002_v2_schema_sync
docker exec acip-api alembic upgrade head

echo "[init-db] Done. Login: admin / ChangeMe123!"
