#!/usr/bin/env bash
# ACIP production health verification
set -euo pipefail

BASE_URL="${ACIP_BASE_URL:-http://localhost}"
API="$BASE_URL/api/v1"

fail=0
check() {
  local name="$1" url="$2" expect="${3:-200}"
  code="$(curl -s -o /dev/null -w '%{http_code}' "$url" || echo 000)"
  if [ "$code" = "$expect" ]; then
    echo "[ok] $name ($code)"
  else
    echo "[FAIL] $name expected $expect got $code — $url" >&2
    fail=1
  fi
}

check "liveness" "$API/health"
check "readiness" "$API/ready"
check "monitoring" "$API/monitoring/health"
check "nginx" "$BASE_URL/health" 200

if [ "$fail" -eq 0 ]; then
  echo "All health checks passed."
else
  exit 1
fi
