#!/usr/bin/env bash
set -euo pipefail

readonly REAL_AGENT_BROWSER="/usr/bin/agent-browser"
readonly BROWSER_CACHE_DIR="/data/.hermes/profiles/orchestrator/home/.agent-browser/browsers"
readonly LOCK_TIMEOUT_SECONDS="${AGENT_BROWSER_LOCK_TIMEOUT_SECONDS:-90}"
readonly COMMAND_TIMEOUT_SECONDS="${AGENT_BROWSER_COMMAND_TIMEOUT_SECONDS:-300}"
readonly HH_LEGACY_PROFILE="/data/.hermes/profiles/orchestrator/.chrome-hh"
readonly HH_DISCOVERY_PROFILE="/data/.hermes/profiles/orchestrator/.chrome-hh-discovery"
readonly HH_APPLY_PROFILE="/data/.hermes/profiles/orchestrator/.chrome-hh-apply"
readonly HH_CHATS_PROFILE="/data/.hermes/profiles/orchestrator/.chrome-hh-chats"
readonly HH_LEASE_HELPER="/data/.hermes/profiles/orchestrator/scripts/hh_browser_lease.py"

[[ -x "$REAL_AGENT_BROWSER" ]] || { echo "agent-browser binary not found" >&2; exit 127; }
BROWSER_EXECUTABLE="$(find "$BROWSER_CACHE_DIR" -type f -name chrome -perm -111 2>/dev/null | sort -V | tail -n 1)"
[[ -x "$BROWSER_EXECUTABLE" ]] || { echo "persistent Chrome executable not found" >&2; exit 127; }

# --- Fingerprint hardening -------------------------------------------------
# HH scores the *submit request* against browser/network consistency. Up to
# 2026-11-21 every launch advertised headless Chrome: "HeadlessChrome" UA,
# en-US locale, UTC clock and navigator.webdriver === true, while the resume is
# Moscow-based. That mismatch is the strongest antifraud signal we control, and
# it is what the captcha streak statistics point at (captcha clusters per
# session, not per vacancy: 5% after a clean submit, 48% after one captcha,
# 61% after two), so the flags are set on every launch instead of being retried
# away at submit time.
# Verified 2026-11-21 against httpbin.org/headers + JS probe:
#   UA  ...Chrome/<major>.0.0.0 Safari/537.36, Accept-Language ru-RU,ru;q=0.9,
#   navigator.language ru-RU, navigator.languages [ru-RU,ru,en-US,en],
#   navigator.webdriver undefined, TZ Europe/Moscow, window 1440x900.
# AGENT_BROWSER_ARGS is comma-separated (space-separated values are ignored,
# verified) and Chrome's own --window-size value may contain a comma.
chrome_build="$(basename "$(dirname "$BROWSER_EXECUTABLE")")"
chrome_major="${chrome_build#chrome-}"
chrome_major="${chrome_major%%.*}"
export TZ="${TZ:-Europe/Moscow}"
export AGENT_BROWSER_USER_AGENT="${AGENT_BROWSER_USER_AGENT:-Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/${chrome_major}.0.0.0 Safari/537.36}"
export AGENT_BROWSER_ARGS="${AGENT_BROWSER_ARGS:---disable-blink-features=AutomationControlled,--window-size=1440,900,--accept-lang=ru-RU}"
export AGENT_BROWSER_INIT_SCRIPTS="${AGENT_BROWSER_INIT_SCRIPTS:-/data/.hermes/profiles/orchestrator/scripts/hh_stealth_init.js}"

profile="${AGENT_BROWSER_PROFILE:-}"
requested_session="${AGENT_BROWSER_SESSION:-}"
previous=""
for argument in "$@"; do
  if [[ "$argument" == --profile=* ]]; then
    profile="${argument#--profile=}"
  elif [[ "$previous" == "--profile" ]]; then
    profile="$argument"
  elif [[ "$argument" == --session=* ]]; then
    requested_session="${argument#--session=}"
  elif [[ "$previous" == "--session" ]]; then
    requested_session="$argument"
  fi
  previous="$argument"
done

# Older HH skill snapshots used session aliases instead of the canonical
# profile path. Route those calls into the isolated workflow profile rather
# than allowing agent-browser to create another temporary Chrome/controller.
if [[ "$profile" != "$HH_DISCOVERY_PROFILE" && "$profile" != "$HH_APPLY_PROFILE" && "$profile" != "$HH_CHATS_PROFILE" ]]; then
  case "$requested_session" in
    ""|default)
      [[ ! -s /tmp/hermes-hh-browser-lease.json ]] || profile="$HH_LEGACY_PROFILE"
      ;;
    apply|hh-apply|hermes-hh-apply)
      profile="$HH_APPLY_PROFILE"
      ;;
    discovery|hermes-hh-discovery|hermes-hh-disco)
      profile="$HH_DISCOVERY_PROFILE"
      ;;
    hh|hermes-hh)
      profile="$HH_LEGACY_PROFILE"
      ;;
  esac
fi

is_hh_profile=false
lock_file="/tmp/hermes-agent-browser.lock"
heartbeat_file="/tmp/hermes-agent-browser.last-command"
case "$profile" in
  "$HH_DISCOVERY_PROFILE")
    is_hh_profile=true
    export AGENT_BROWSER_SESSION="hermes-hh-discovery"
    export HH_BROWSER_LEASE_STATE="/tmp/hermes-hh-browser-lease-discovery.json"
    export HH_BROWSER_LEASE_LOCK="/tmp/hermes-hh-browser-lease-discovery.lock"
    lock_file="/tmp/hermes-agent-browser-discovery.lock"
    heartbeat_file="/tmp/hermes-agent-browser-discovery.last-command"
    ;;
  "$HH_APPLY_PROFILE")
    is_hh_profile=true
    export AGENT_BROWSER_SESSION="hermes-hh-apply"
    export HH_BROWSER_LEASE_STATE="/tmp/hermes-hh-browser-lease-apply.json"
    export HH_BROWSER_LEASE_LOCK="/tmp/hermes-hh-browser-lease-apply.lock"
    lock_file="/tmp/hermes-agent-browser-apply.lock"
    heartbeat_file="/tmp/hermes-agent-browser-apply.last-command"
    ;;
  "$HH_LEGACY_PROFILE")
    is_hh_profile=true
    export AGENT_BROWSER_SESSION="hermes-hh"
    ;;
  "$HH_CHATS_PROFILE")
    is_hh_profile=true
    export AGENT_BROWSER_SESSION="hermes-hh-chats"
    export HH_BROWSER_LEASE_STATE="/tmp/hermes-hh-browser-lease-chats.json"
    export HH_BROWSER_LEASE_LOCK="/tmp/hermes-hh-browser-lease-chats.lock"
    lock_file="/tmp/hermes-agent-browser-chats.lock"
    heartbeat_file="/tmp/hermes-agent-browser-chats.last-command"
    ;;
esac

if [[ "$is_hh_profile" == true && -x "$HH_LEASE_HELPER" ]]; then
  # All HH aliases share one profile, controller and command lock.
  profile="$HH_LEGACY_PROFILE"
  export AGENT_BROWSER_SESSION="hermes-hh-shared"
  lock_file="/tmp/hermes-agent-browser.lock"
  heartbeat_file="/tmp/hermes-agent-browser.last-command"
  # Every HH caller (preflight, cron LLM and operator SSH) must resolve the
  # same daemon socket.  Railway commands otherwise inherit different HOME
  # values and silently start competing controllers for one Chrome profile.
  export HOME="/data/.hermes/profiles/orchestrator/home"
  unset AGENT_BROWSER_SOCKET_DIR
  # Preflight and the cron model run are separate processes, so exported shell
  # variables do not cross that boundary. The exclusive active lease is the
  # handoff: consume it directly instead of depending on a transported token.
  #
  # The watchdog and the preflight idle-apply cleanup are deterministic
  # recovery probes that run *before* any workflow lease exists. Rejecting
  # them with HH_BROWSER_LEASE_REQUIRED made every session probe fail and
  # surfaced as HH_BROWSER_UNAVAILABLE open_favorites_failed. When no lease is
  # held, take a short internal probe lease; the consume-active call then
  # charges it (and refreshes its deadline) exactly like a workflow lease.
  if ! python3 "$HH_LEASE_HELPER" consume-active 2>/dev/null; then
    python3 "$HH_LEASE_HELPER" acquire hh-probe --ttl 120 --max-commands 200 >/dev/null 2>&1 || true
    python3 "$HH_LEASE_HELPER" consume-active
  fi

  # Canonical routing wins over legacy CLI options. Keeping an old --session
  # would override AGENT_BROWSER_SESSION and recreate the duplicate daemon.
  forwarded_args=()
  skip_next=false
  for argument in "$@"; do
    if [[ "$skip_next" == true ]]; then
      skip_next=false
      continue
    fi
    case "$argument" in
      --profile|--session)
        skip_next=true
        ;;
      --profile=*|--session=*)
        ;;
      --session-name|--session-name=*)
        echo "HH_BROWSER_SESSION_NAME_FORBIDDEN" >&2
        exit 75
        ;;
      *)
        forwarded_args+=("$argument")
        ;;
    esac
  done
  set -- --profile "$profile" "${forwarded_args[@]}"
fi

touch "$heartbeat_file"
parent_pid=$$
(
  while kill -0 "$parent_pid" 2>/dev/null; do
    touch "$heartbeat_file"
    sleep 10
  done
) >/dev/null 2>&1 &

exec /usr/bin/flock --close -w "$LOCK_TIMEOUT_SECONDS" "$lock_file" \
  /usr/bin/timeout --foreground --signal=TERM --kill-after=10s \
  "$COMMAND_TIMEOUT_SECONDS" "$REAL_AGENT_BROWSER" --executable-path "$BROWSER_EXECUTABLE" "$@"
