#!/usr/bin/env bash
# ACIP restore helper — review manifest and restore SQL Server first.
# Usage: ./scripts/ops/restore.sh <backup_timestamp_dir>
set -euo pipefail

if [ $# -lt 1 ]; then
  echo "Usage: $0 <backup_dir>" >&2
  exit 1
fi

BACKUP_DIR="$1"
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
COMPOSE_FILE="${COMPOSE_FILE:-$ROOT_DIR/docker/docker-compose.prod.yml}"

if [ ! -f "$BACKUP_DIR/manifest/backup.json" ]; then
  echo "Invalid backup directory: missing manifest" >&2
  exit 1
fi

echo "[restore] STOP application workers before restoring databases."
echo "[restore] Backup: $BACKUP_DIR"
echo "[restore] Compose: $COMPOSE_FILE"
echo
echo "SQL Server example:"
echo "  docker compose -f $COMPOSE_FILE stop api worker celery-beat"
echo "  docker compose -f $COMPOSE_FILE exec sqlserver sqlcmd -S localhost -U sa -P \"\$MSSQL_SA_PASSWORD\" -C \\"
echo "    -Q \"RESTORE DATABASE [acip] FROM DISK = N'/backups/<file>.bak' WITH REPLACE\""
echo
echo "Redis:"
echo "  docker compose -f $COMPOSE_FILE stop worker"
echo "  docker compose -f $COMPOSE_FILE cp $BACKUP_DIR/redis/dump.rdb redis:/data/dump.rdb"
echo "  docker compose -f $COMPOSE_FILE restart redis"
echo
echo "Neo4j:"
echo "  docker compose -f $COMPOSE_FILE exec neo4j neo4j-admin database load neo4j --from-path=/backups --overwrite-destination=true"
echo
echo "After restore: alembic upgrade head, restart graph sync and intelligence indexing."
