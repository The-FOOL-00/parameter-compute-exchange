#!/usr/bin/env bash
# Queue tick (Path A/WSL): cron every 15 min, no session attached.
# Advances any running/pending plan listed in queue/ACTIVE_PLANS and appends status.
set -u
cd "$(dirname "${BASH_SOURCE[0]}")/.."
TS=$(date -u +%FT%TZ)
echo "[$TS] tick" >> ops/STATUS.md
while read -r PLAN; do
  [ -z "$PLAN" ] && continue
  case "$PLAN" in \#*) continue;; esac
  if ! pgrep -f "src.ptc.orchestrator" >/dev/null; then
    echo "[$TS] advancing $PLAN" >> ops/STATUS.md
    ( .venv/bin/activate 2>/dev/null || true
      python -m src.ptc.orchestrator --plan "$PLAN" >> "logs/tick_$(date +%F).log" 2>&1 )
  else
    echo "[$TS] orchestrator already running" >> ops/STATUS.md
  fi
done < queue/ACTIVE_PLANS
