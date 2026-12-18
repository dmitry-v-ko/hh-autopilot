#!/usr/bin/env bash
set -euo pipefail

readonly ROOT="/data/.hermes/profiles/orchestrator"

# Discovery ALWAYS searches. A Favorites backlog is the apply path's problem, not
# discovery's: gating search on it starves the queue and hides an apply slot that
# is not consuming. The gate value is printed for observability only and never
# stops the run. Rule fixed 2026-11-24 on the owner's instruction.
python3 "$ROOT/scripts/hh_backlog_gate.py" --mode discovery || true

base_output="$("$ROOT/scripts/hh_discovery_preflight.sh")"
printf '%s\n' "$base_output"

# The base preflight owns recovery, browser health, and the discovery lease.
[[ "$base_output" == *"LEASE_READY owner=discovery"* ]] || exit 0

status=0
python3 "$ROOT/scripts/hh_discovery_fastcheck.py" || status=$?
if [[ "$status" -eq 10 ]]; then
  HH_BROWSER_LEASE_STATE=/tmp/hermes-hh-browser-lease-discovery.json \
    HH_BROWSER_LEASE_LOCK=/tmp/hermes-hh-browser-lease-discovery.lock \
    python3 "$ROOT/scripts/hh_browser_lease.py" release-active >/dev/null 2>&1 || true
  printf 'DISCOVERY_SKIPPED all results on the only page are terminal\n'
  printf '{"wakeAgent":false}\n'
fi
