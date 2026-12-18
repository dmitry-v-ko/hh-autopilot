#!/usr/bin/env bash
# Cron wrapper for the HH chats process: rejections -> leave, employer
# questions -> context for the model. Logic lives in hh_chats_preflight.py.
set +x
set -uo pipefail
readonly ROOT="/data/.hermes/profiles/orchestrator"
exec /usr/bin/env python3 "$ROOT/scripts/hh_chats_preflight.py" "$@"
