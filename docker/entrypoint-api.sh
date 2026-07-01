#!/bin/bash
set -euo pipefail

if [ "${RUN_MIGRATIONS_ON_STARTUP:-false}" = "true" ]; then
  echo "[entrypoint] Running Alembic migrations..."
  alembic upgrade head
fi

exec "$@"
