#!/bin/sh
set -eu
cd /app
export PYTHONPATH="${PYTHONPATH:-/app}"
python scripts/enroll_bootstrap_agent.py
# Register every compiled domain kit before serving, so the first agent to
# authenticate receives the blocks in its session grant.
BLOCK_KITS_DIR="${BLOCK_KITS_DIR:-/app/domain-kits/generated}"
if ls "$BLOCK_KITS_DIR"/*.json >/dev/null 2>&1; then
  python -m hive.admin_cli blocks register "$BLOCK_KITS_DIR"
fi
exec python -m uvicorn hive.main:app --host 0.0.0.0 --port "${PORT:-10000}"
