#!/usr/bin/env bash
# Production deployment helper
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
COMPOSE_FILE="$ROOT_DIR/docker/docker-compose.prod.yml"
MONITORING_FILE="$ROOT_DIR/docker/docker-compose.monitoring.yml"

cd "$ROOT_DIR"

echo "[deploy] Pull/build images"
docker compose -f "$COMPOSE_FILE" build --pull

echo "[deploy] Start core stack"
docker compose -f "$COMPOSE_FILE" up -d

echo "[deploy] Wait for API readiness"
for i in $(seq 1 30); do
  if curl -sf http://localhost/api/v1/ready >/dev/null 2>&1; then
    echo "[deploy] API ready"
    break
  fi
  sleep 5
done

if [ "${ENABLE_MONITORING:-false}" = "true" ]; then
  docker compose -f "$COMPOSE_FILE" -f "$MONITORING_FILE" up -d
fi

"$ROOT_DIR/scripts/ops/health-check.sh"
echo "[deploy] Complete"
