#!/usr/bin/env bash
# ACIP backup orchestration — run from project root.
# Usage: ./scripts/ops/backup.sh [backup_root]
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
BACKUP_ROOT="${1:-${BACKUP_ROOT:-$ROOT_DIR/backups}}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DEST="$BACKUP_ROOT/$STAMP"
COMPOSE_FILE="${COMPOSE_FILE:-$ROOT_DIR/docker/docker-compose.prod.yml}"

mkdir -p "$DEST"/{sqlserver,redis,neo4j,qdrant,manifest}

log() { echo "[backup] $*"; }

log "Writing manifest to $DEST"
cat >"$DEST/manifest/backup.json" <<EOF
{
  "timestamp_utc": "$STAMP",
  "compose_file": "$COMPOSE_FILE",
  "components": ["sqlserver", "redis", "neo4j", "qdrant"]
}
EOF

if command -v docker >/dev/null 2>&1; then
  log "SQL Server full backup"
  docker compose -f "$COMPOSE_FILE" exec -T sqlserver \
    /opt/mssql-tools18/bin/sqlcmd -S localhost -U sa -P "${MSSQL_SA_PASSWORD}" -C \
    -Q "BACKUP DATABASE [acip] TO DISK = N'/backups/${STAMP}_acip.bak' WITH INIT, COMPRESSION" \
    || log "WARN: SQL backup failed — verify database exists and password is set"

  log "Redis RDB snapshot"
  docker compose -f "$COMPOSE_FILE" exec -T redis redis-cli BGSAVE || true
  docker compose -f "$COMPOSE_FILE" cp redis:/data/dump.rdb "$DEST/redis/dump.rdb" 2>/dev/null \
    || log "WARN: Redis dump copy skipped"

  log "Neo4j stop-and-copy (brief downtime) — use neo4j-admin for online backup in HA setups"
  docker compose -f "$COMPOSE_FILE" exec -T neo4j \
    neo4j-admin database dump neo4j --to-path=/backups --overwrite-destination=true 2>/dev/null \
    || log "WARN: Neo4j dump skipped"

  log "Qdrant snapshot"
  docker compose -f "$COMPOSE_FILE" exec -T qdrant \
    wget -qO- "http://localhost:6333/collections" >"$DEST/qdrant/collections.json" \
    || log "WARN: Qdrant metadata export skipped"
else
  log "Docker not available — wrote manifest only"
fi

log "Backup complete: $DEST"
