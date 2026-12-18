#!/usr/bin/env bash
# Cron wrapper: signal an invitation to continue the dialogue (telegram/whatsapp
# contact, phone, call-booking link, form) the moment it appears in an HH chat.
# Read-only: chat list + one thread per fresh invite, no writes to hh.
set +x
set -uo pipefail
readonly ROOT="/data/.hermes/profiles/orchestrator"
exec /usr/bin/env python3 "$ROOT/scripts/hh_invite_watch.py" "$@"
