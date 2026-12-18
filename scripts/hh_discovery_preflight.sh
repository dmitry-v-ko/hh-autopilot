#!/usr/bin/env bash
set -euo pipefail

readonly ROOT="/data/.hermes/profiles/orchestrator"
readonly LEASE_HELPER="$ROOT/scripts/hh_browser_lease.py"
readonly PENDING_HELPER="$ROOT/skills/hh-job-search/hh-vacancy-monitor/scripts/pending_favorites.py"
readonly CHECKPOINT_OUTBOX="$ROOT/state/hh_discovery_checkpoint.json"
readonly CHECKPOINT_ARCHIVE="$ROOT/state/hh-discovery-checkpoints"
export HH_BROWSER_PROFILE="$ROOT/.chrome-hh-discovery"
export HH_BROWSER_SESSION="hermes-hh-discovery"
export HH_BROWSER_LEASE_STATE="/tmp/hermes-hh-browser-lease-discovery.json"
export HH_BROWSER_LEASE_LOCK="/tmp/hermes-hh-browser-lease-discovery.lock"

close_idle_apply_browser() {
  (
    export HH_BROWSER_PROFILE="$ROOT/.chrome-hh-apply"
    export HH_BROWSER_SESSION="hermes-hh-apply"
    export HH_BROWSER_LEASE_STATE="/tmp/hermes-hh-browser-lease-apply.json"
    export HH_BROWSER_LEASE_LOCK="/tmp/hermes-hh-browser-lease-apply.lock"
    local token proc_dir executable item session found=false
    token="$(python3 "$LEASE_HELPER" acquire discovery-idle-apply-cleanup --ttl 60 --max-commands 3 2>/dev/null)" || exit 0
    trap 'python3 "$LEASE_HELPER" release "$token" >/dev/null 2>&1 || true' EXIT
    for proc_dir in /proc/[0-9]*; do
      executable="$(readlink "$proc_dir/exe" 2>/dev/null || true)"
      case "${executable##*/}" in
        agent-browser-linux-x64|hermes-agent-browser) ;;
        *) continue ;;
      esac
      session=""
      while IFS= read -r -d '' item; do
        case "$item" in AGENT_BROWSER_SESSION=*) session="${item#*=}" ;; esac
      done <"$proc_dir/environ" 2>/dev/null || true
      if [[ "$session" == "hermes-hh-apply" ]]; then
        found=true
        break
      fi
    done
    [[ "$found" == true ]] || exit 0
    /usr/local/bin/agent-browser --profile "$HH_BROWSER_PROFILE" close >/dev/null 2>&1 || true
  )
}

# Recover a completed scoring checkpoint before browser work. add-file is
# idempotent; archive only after the queue write and ledger prune succeed.
if [[ -s "$CHECKPOINT_OUTBOX" ]]; then
  if python3 "$PENDING_HELPER" add-file "$CHECKPOINT_OUTBOX"; then
    python3 "$PENDING_HELPER" prune-ledger
    mkdir -p "$CHECKPOINT_ARCHIVE"
    mv "$CHECKPOINT_OUTBOX" "$CHECKPOINT_ARCHIVE/$(date -u +%Y%m%dT%H%M%SZ)-$$.json"
    echo "DISCOVERY_CHECKPOINT_RECOVERED"
  else
    mkdir -p "$CHECKPOINT_ARCHIVE"
    mv "$CHECKPOINT_OUTBOX" "$CHECKPOINT_ARCHIVE/$(date -u +%Y%m%dT%H%M%SZ)-$$.invalid.json"
    echo "DISCOVERY_CHECKPOINT_INVALID_ARCHIVED"
  fi
fi

# Apply and discovery never need to keep two idle Chromium trees resident.
# If apply is not leased, close its controller before discovery starts; the
# next apply preflight restores the persistent profile via its watchdog.
close_idle_apply_browser

lease_token=""
# Discovery is the top of the funnel: a skipped search means no new favorites, no
# applications and, days later, no questionnaires. A busy browser is transient, so
# wait it out — the same medicine that fixed the apply slot. A final skip always
# says why, because "wakeAgent=false" alone reads like "nothing to do".
for attempt in 1 2 3 4 5 6 7 8 9 10 11 12; do
  if lease_token="$(python3 "$LEASE_HELPER" acquire discovery --ttl 300 --max-commands 500 2>/dev/null)" && [[ -n "$lease_token" ]]; then
    break
  fi
  lease_token=""
  echo "DISCOVERY_LEASE_WAIT attempt=$attempt attempt_of=12 holder=$(python3 "$LEASE_HELPER" status 2>/dev/null | tail -1)"
  sleep 8
done
if [[ -z "$lease_token" ]]; then
  echo "DISCOVERY_SKIPPED reason=lease_busy holder=$(python3 "$LEASE_HELPER" status 2>/dev/null | tail -1)"
  echo '{"wakeAgent":false}'
  exit 0
fi
export HH_BROWSER_LEASE_TOKEN="$lease_token"
keep_lease=false
cleanup() {
  if [[ "$keep_lease" == false ]]; then
    python3 "$LEASE_HELPER" release "$lease_token" >/dev/null 2>&1 || true
  fi
}
trap cleanup EXIT

"$ROOT/scripts/hh-session-watchdog.sh"
# Renew for five minutes between browser commands. Discovery normally finishes
# well inside that window; a capped run then releases itself before the apply
# slot ten minutes after discovery starts, allowing apply to reclaim Chrome PIDs.
python3 "$LEASE_HELPER" set-budget "$lease_token" 60 --ttl 300
printf 'LEASE_READY owner=discovery budget=60 release_command="HH_BROWSER_LEASE_STATE=/tmp/hermes-hh-browser-lease-discovery.json HH_BROWSER_LEASE_LOCK=/tmp/hermes-hh-browser-lease-discovery.lock python3 /data/.hermes/profiles/orchestrator/scripts/hh_browser_lease.py release-active"\n'
keep_lease=true
