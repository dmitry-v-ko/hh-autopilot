#!/usr/bin/env bash
# Delayed gateway restart (runs after this reply is delivered), clears the stale
# update fence, then re-triggers the HH chats job so the whole path is proven.
set -uo pipefail
LOG=/tmp/hh_restart_check.log
: > "$LOG"
exec >>"$LOG" 2>&1

log() { printf '%s %s\n' "$(date -u +%H:%M:%S)" "$*"; }

log "waiting 25s before restart so the pending reply is delivered"
sleep 25

log "marker before: $(cat /data/.hermes/.hermes-update-in-progress 2>/dev/null | tr '\n' ' ' || echo absent)"
log "restarting gateway"
hermes gateway restart
log "restart rc=$?"
sleep 45

log "marker after: $(cat /data/.hermes/.hermes-update-in-progress 2>/dev/null | tr '\n' ' ' || echo absent)"
log "gateway status: $(hermes gateway status 2>&1 | tail -3 | tr '\n' ' ')"
log "triggering job 224d635a55e9"
hermes cron run 224d635a55e9
log "run rc=$?"
sleep 90
log "runs:"
hermes cron runs 224d635a55e9 2>&1 | head -6
log "state reported=$(python3 -c 'import json;print(len(json.load(open("/data/.hermes/profiles/orchestrator/state/hh_chats_state.json"))["reported"]))' 2>&1)"
log "done"
