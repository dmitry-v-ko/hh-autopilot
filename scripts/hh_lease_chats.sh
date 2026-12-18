#!/bin/bash
# Лиза для чатов/анкет hh: один и тот же state-файл, что ждёт agent-browser-wrapper
# для профиля .chrome-hh-chats. Без этих экспортов acquire уходит в дефолтный
# /tmp/hermes-hh-browser-lease.json, а wrapper его не видит и отдаёт NOT_OWNED.
set -euo pipefail
export HH_BROWSER_LEASE_STATE=/tmp/hermes-hh-browser-lease-chats.json
export HH_BROWSER_LEASE_LOCK=/tmp/hermes-hh-browser-lease-chats.lock
exec python3 /data/.hermes/profiles/orchestrator/scripts/hh_browser_lease.py "$@"
