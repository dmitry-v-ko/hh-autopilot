#!/usr/bin/env bash
set +x
set -euo pipefail

readonly ROOT="/data/.hermes/profiles/orchestrator"
# Restore the volume-owned wrapper when the container is replaced.
if [[ -f "$ROOT/scripts/agent-browser-wrapper.sh" ]]; then
  install -m 755 "$ROOT/scripts/agent-browser-wrapper.sh" /usr/local/bin/agent-browser
fi
readonly ENV_FILE="$ROOT/.env"
readonly PROFILE="$ROOT/.chrome-hh"
readonly SESSION="hermes-hh-shared"

export HOME="$ROOT/home"
export AGENT_BROWSER_SESSION="$SESSION"
# Watchdog probes are recovery checks, not long interactive browser actions.
# Keep each probe short so a wedged controller reaches the existing orphaned-
# browser recovery path instead of blocking the apply scheduler for minutes.
export AGENT_BROWSER_COMMAND_TIMEOUT_SECONDS="${AGENT_BROWSER_COMMAND_TIMEOUT_SECONDS:-20}"
unset AGENT_BROWSER_SOCKET_DIR
AB=(/usr/local/bin/agent-browser --profile "$PROFILE")

reap_legacy_hh_sessions() {
  local proc_dir comm item session pid parent candidate changed
  local -a roots=() victims=()

  for proc_dir in /proc/[0-9]*; do
    [[ -r "$proc_dir/comm" && -r "$proc_dir/environ" ]] || continue
    IFS= read -r comm <"$proc_dir/comm" || continue
    case "$comm" in
      agent-browser-lin|hermes-agent-br) ;;
      *) continue ;;
    esac
    session=""
    while IFS= read -r -d '' item; do
      case "$item" in
        AGENT_BROWSER_SESSION=*) session="${item#*=}" ;;
      esac
    done <"$proc_dir/environ" 2>/dev/null || true
    case "$session" in
      apply|discovery|hh|hh-apply|hermes-hh) roots+=("${proc_dir##*/}") ;;
    esac
  done

  ((${#roots[@]} > 0)) || return 0
  victims=("${roots[@]}")
  changed=true
  while [[ "$changed" == true ]]; do
    changed=false
    for proc_dir in /proc/[0-9]*; do
      [[ -r "$proc_dir/status" ]] || continue
      pid="${proc_dir##*/}"
      parent=""
      while read -r item candidate _; do
        [[ "$item" == "PPid:" ]] && { parent="$candidate"; break; }
      done <"$proc_dir/status" 2>/dev/null || true
      [[ -n "$parent" ]] || continue
      for candidate in "${victims[@]}"; do
        [[ "$parent" == "$candidate" ]] || continue
        case " ${victims[*]} " in
          *" $pid "*) ;;
          *) victims+=("$pid"); changed=true ;;
        esac
        break
      done
    done
  done

  for pid in "${victims[@]}"; do
    kill -KILL "$pid" 2>/dev/null || true
  done
  echo "HH_LEGACY_BROWSER_REAPED count=${#victims[@]}" >&2
}

# This uses shell builtins only, so it still works when legacy Chrome trees
# have exhausted the container PID cgroup and external recovery tools cannot
# fork. Canonical discovery/apply sessions are never selected.
reap_legacy_hh_sessions

HH_EMAIL="$(sed -n 's/^HH_EMAIL=//p' "$ENV_FILE" | tail -n 1)"
HH_PASSWORD="$(sed -n 's/^HH_PASSWORD=//p' "$ENV_FILE" | tail -n 1)"
: "$HH_EMAIL"; : "$HH_PASSWORD"
export HH_EMAIL HH_PASSWORD

snapshot="$(mktemp)"
trap 'rm -f "$snapshot"' EXIT

# The snapshot lives in mktemp and used to vanish with the trap, so every
# HH_AUTH_STATE_UNKNOWN failure was undiagnosable.  Persist the last probe for
# the operator path (bounded: keep the 5 newest pairs).
keep_auth_evidence() {
  local reason="${1:-unknown}" dir stamp
  dir="$ROOT/state/hh_auth_evidence"
  stamp="$(date -u +%Y%m%dT%H%M%SZ)"
  mkdir -p "$dir" 2>/dev/null || return 0
  cp -f "$snapshot" "$dir/${stamp}_${reason}.snapshot.txt" 2>/dev/null || true
  "${AB[@]}" get url 2>/dev/null >"$dir/${stamp}_${reason}.url" || true
  printf '%s\n' "$reason" >"$dir/latest_reason" 2>/dev/null || true
  # ls -t keeps the newest first; everything past the 10th line is dropped.
  ls -1t "$dir" 2>/dev/null | tail -n +11 | while IFS= read -r file; do
    rm -f "$dir/$file" 2>/dev/null || true
  done
  return 0
}

is_favorites_url() {
  [[ "$1" == "https://hh.ru/applicant/favorite_vacancies"* \
    || "$1" == "https://hh.ru/applicant/favorites?tab=vacancies"* ]]
}

open_favorites() {
  local attempt cur
  for attempt in 1 2 3; do
    cur="$("${AB[@]}" get url 2>/dev/null || true)"
    if is_favorites_url "$cur" \
      && "${AB[@]}" wait 1200 >/dev/null \
      && "${AB[@]}" snapshot -i >"$snapshot"; then
      return 0
    fi
    if "${AB[@]}" open "https://hh.ru/applicant/favorite_vacancies" >/dev/null \
      && "${AB[@]}" wait 1200 >/dev/null \
      && "${AB[@]}" snapshot -i >"$snapshot"; then
      return 0
    fi
    sleep 2
  done
  return 1
}

recover_stale_singleton() {
  local proc_dir cmdline executable stamp stash file
  for proc_dir in /proc/[0-9]*; do
    [[ -r "$proc_dir/cmdline" ]] || continue
    executable="$(readlink "$proc_dir/exe" 2>/dev/null || true)"
    case "${executable##*/}" in
      chrome|chromium|chromium-browser) ;;
      *) continue ;;
    esac
    cmdline="$(tr '\0' ' ' <"$proc_dir/cmdline" 2>/dev/null || true)"
    case "$cmdline" in
      *"--user-data-dir=$PROFILE"*"--type="*) ;;
      *"--user-data-dir=$PROFILE"*) return 1 ;;
    esac
  done
  [[ -e "$PROFILE/SingletonLock" || -L "$PROFILE/SingletonLock" ]] || return 1
  stamp="$(date +%Y%m%dT%H%M%SZ)"
  stash="/tmp/hh-stale-singleton-${SESSION//[^a-zA-Z0-9_.-]/_}-$stamp"
  mkdir -p "$stash"
  for file in SingletonLock SingletonCookie SingletonSocket; do
    [[ -e "$PROFILE/$file" || -L "$PROFILE/$file" ]] || continue
    mv "$PROFILE/$file" "$stash/"
  done
}

browser_controller_alive() {
  local proc_dir executable controller_home controller_session
  for proc_dir in /proc/[0-9]*; do
    executable="$(readlink "$proc_dir/exe" 2>/dev/null || true)"
    case "${executable##*/}" in
      agent-browser-linux-x64|hermes-agent-browser) ;;
      *) continue ;;
    esac
    controller_home="$(tr '\0' '\n' <"$proc_dir/environ" 2>/dev/null | sed -n 's/^HOME=//p' || true)"
    controller_session="$(tr '\0' '\n' <"$proc_dir/environ" 2>/dev/null | sed -n 's/^AGENT_BROWSER_SESSION=//p' || true)"
    [[ "$controller_home" == "$ROOT/home" ]] || continue
    [[ "$controller_session" == "$SESSION" || "$controller_session" == "${SESSION:0:16}" ]] || continue
    return 0
  done
  return 1
}

canonical_controller_pids() {
  local proc_dir executable controller_home controller_session
  for proc_dir in /proc/[0-9]*; do
    executable="$(readlink "$proc_dir/exe" 2>/dev/null || true)"
    case "${executable##*/}" in
      agent-browser-linux-x64|hermes-agent-browser) ;;
      *) continue ;;
    esac
    controller_home="$(tr '\0' '\n' <"$proc_dir/environ" 2>/dev/null | sed -n 's/^HOME=//p' || true)"
    controller_session="$(tr '\0' '\n' <"$proc_dir/environ" 2>/dev/null | sed -n 's/^AGENT_BROWSER_SESSION=//p' || true)"
    [[ "$controller_home" == "$ROOT/home" ]] || continue
    [[ "$controller_session" == "$SESSION" || "$controller_session" == "${SESSION:0:16}" ]] || continue
    printf '%s\n' "${proc_dir##*/}"
  done
}

canonical_chrome_pids() {
  local proc_dir cmdline executable
  for proc_dir in /proc/[0-9]*; do
    [[ -r "$proc_dir/cmdline" ]] || continue
    executable="$(readlink "$proc_dir/exe" 2>/dev/null || true)"
    case "${executable##*/}" in
      chrome|chromium|chromium-browser) ;;
      *) continue ;;
    esac
    cmdline="$(tr '\0' ' ' <"$proc_dir/cmdline" 2>/dev/null || true)"
    case "$cmdline" in
      *"--user-data-dir=$PROFILE"*) printf '%s\n' "${proc_dir##*/}" ;;
    esac
  done
}

recover_orphaned_canonical_browser() {
  local pid remaining controllers attempt
  mapfile -t remaining < <(canonical_chrome_pids)
  if ((${#remaining[@]} == 0)); then
    [[ -e "$PROFILE/SingletonLock" || -L "$PROFILE/SingletonLock" ]] || return 1
    # A failed launch can leave a live controller with no Chrome.  That
    # controller cannot recover while the profile still carries a lock from
    # the previous container, so stop only this canonical session first.
    mapfile -t controllers < <(canonical_controller_pids)
    for pid in "${controllers[@]}"; do
      kill -TERM "$pid" 2>/dev/null || true
    done
    sleep 1
    mapfile -t controllers < <(canonical_controller_pids)
    for pid in "${controllers[@]}"; do
      kill -KILL "$pid" 2>/dev/null || true
    done
    recover_stale_singleton
    return
  fi
  browser_controller_alive && return 1

  # The CLI controller is gone, so this Chrome tree cannot be reached or
  # reused.  Stop only processes tied to the canonical HH profile, then let
  # the existing stale-singleton recovery quarantine their metadata.
  for pid in "${remaining[@]}"; do
    kill -TERM "$pid" 2>/dev/null || true
  done
  for attempt in {1..10}; do
    sleep 1
    mapfile -t remaining < <(canonical_chrome_pids)
    ((${#remaining[@]} == 0)) && break
  done
  if ((${#remaining[@]} > 0)); then
    for pid in "${remaining[@]}"; do
      kill -KILL "$pid" 2>/dev/null || true
    done
    sleep 1
  fi
  mapfile -t remaining < <(canonical_chrome_pids)
  ((${#remaining[@]} == 0)) || return 1
  recover_stale_singleton
}

is_login_page() {
  grep -qiE 'Войти с.?паролем|Log in|Sign in|button "Дальше"|button "Continue"|textbox ".*(Почта|Телефон|Email|Phone)|radio "(Почта|Телефон|Email|Phone)"|heading "(Введите пароль|Enter your password)"|button "Войти по коду"' "$snapshot"
}

# HH's second login step ("Введите пароль") keeps the identifier and shows only
# a bullet password field, with no email input and no password switcher.  The
# old flow aborted there (HH_LOGIN_IDENTIFIER_UNAVAILABLE) and the password from
# .env was never tried, surfacing as HH_AUTH_STATE_UNKNOWN.
is_password_only_step() {
  grep -qiE 'heading "(Введите пароль|Enter your password)"' "$snapshot" \
    && ! grep -qiE 'textbox .*@' "$snapshot"
}

is_authenticated_favorites() {
  local cur
  cur="$("${AB[@]}" get url 2>/dev/null || true)"
  is_favorites_url "$cur" || return 1
  ! is_login_page || return 1
  # HH does not render the Favorites heading on every load (the SPA keeps the
  # previous route when a client-side navigation is interrupted), so the
  # header markers alone produced HH_AUTH_STATE_UNKNOWN on a fully logged-in
  # session.  A logged-in header (Избранное / Резюме и профиль / Создать
  # резюме) is equivalent proof: anonymous visitors only ever see "Войти".
  ! grep -qiE '(button|link) "(Войти|Log in|Sign in)"' "$snapshot" || return 1
  grep -qiE 'heading "(Selected vacancies|Избранные вакансии|Отобранные вакансии)"|link "(Resume and profile|Резюме и профиль)|link "Избранное"|button "Создать резюме"' "$snapshot"
}

if ! open_favorites; then
  if recover_orphaned_canonical_browser || recover_stale_singleton; then
    if ! open_favorites; then
      echo "HH_BROWSER_UNAVAILABLE open_after_recovery_failed" >&2
      exit 2
    fi
  else
    echo "HH_BROWSER_UNAVAILABLE open_favorites_failed" >&2
    exit 2
  fi
fi

if is_authenticated_favorites; then
  echo "HH_SESSION_ACTIVE"
  exit 0
fi

if ! is_login_page; then
  keep_auth_evidence "auth_state_unknown"
  echo "HH_AUTH_STATE_UNKNOWN authenticated Favorites markers absent" >&2
  exit 2
fi

"${AB[@]}" find role button click --name "Да, верно" >/dev/null 2>&1 || true
"${AB[@]}" find role button click --name "Понятно" >/dev/null 2>&1 || true
# HH's first login step now defaults to the PHONE credential type: the a11y tree
# shows only `magritte-phone-input-*` fields and `radio "credential-type-phone checked"`.
# `[data-qa="applicant-login-input-email"]` does not exist until the email radio is
# selected, so filling it aborted with HH_LOGIN_IDENTIFIER_UNAVAILABLE and, once the
# flow reached the password step another way, the password fill found no field and
# exited HH_PASSWORD_FIELD_UNAVAILABLE. Always normalize the credential type first.
# The a11y snapshot does not expose data-qa, so `applicant-login-input-email`
# never appears there while the email field is plainly visible as
# `textbox [ref=eNNN] hint="name:login": <адрес>`.  Grepping only for the
# data-qa attribute made this function return 1 on a perfectly normal login
# page, and `set -e` then killed the whole watchdog silently (2026-12-02).
identifier_present() {
  grep -qiE 'applicant-login-input-email|name:login|textbox "[^"]*@' "$snapshot"
}

select_email_credential() {
  is_password_only_step && return 0
  "${AB[@]}" snapshot -i >"$snapshot" 2>/dev/null || true
  identifier_present && return 0
  ("${AB[@]}" click '[data-qa="credential-type-email"]' >/dev/null 2>&1 \
    || "${AB[@]}" find role radio click --name "Почта" >/dev/null 2>&1 \
    || "${AB[@]}" eval "(() => { const r = document.querySelector('[data-qa=\"credential-type-email\"]'); if (r) { r.click(); return 'ok'; } return 'no'; })()" >/dev/null 2>&1) || return 1
  "${AB[@]}" wait 800 >/dev/null 2>&1 || true
  "${AB[@]}" snapshot -i >"$snapshot" 2>/dev/null || true
  identifier_present || return 1
}

if ! is_password_only_step; then
  select_email_credential || true
  if ! ("${AB[@]}" fill '[data-qa="applicant-login-input-email"]' "$HH_EMAIL" >/dev/null 2>&1 \
    || "${AB[@]}" fill '[data-qa="login-input-username"]' "$HH_EMAIL" >/dev/null 2>&1 \
    || "${AB[@]}" fill 'input[type="email"]' "$HH_EMAIL" >/dev/null 2>&1 \
    || "${AB[@]}" fill 'input:not([type="hidden"]):not([type="radio"]):not([type="checkbox"])' "$HH_EMAIL" >/dev/null 2>&1); then
    # HH pre-fills the saved identifier in the a11y textbox (`hint="name:login"`)
    # and offers no data-qa hook for it.  If that field is present the value is
    # already correct, so continue; only a page with no identifier at all is a
    # real block.
    if ! identifier_present; then
      keep_auth_evidence "login_identifier_unavailable"
      echo "HH_LOGIN_IDENTIFIER_UNAVAILABLE" >&2
      exit 2
    fi
  fi
  if ! ("${AB[@]}" click '[data-qa="expand-login-by-password"]' >/dev/null 2>&1 \
    || "${AB[@]}" find role button click --name "Войти спаролем" >/dev/null 2>&1 \
    || "${AB[@]}" find role button click --name "Войти с паролем" >/dev/null 2>&1); then
    keep_auth_evidence "password_route_unavailable"
    echo "HH_PASSWORD_ROUTE_UNAVAILABLE" >&2
    exit 2
  fi
  # "Войти с паролем" swaps the panel for the password step; give it a beat so
  # the snapshot below is not read from the identifier view.
  "${AB[@]}" wait 1500 >/dev/null 2>&1 || true
fi
"${AB[@]}" snapshot -i >"$snapshot"
if is_password_only_step; then
  # Coming straight into step 2 (no identifier step) means the snapshot above is
  # already current. After the identifier step the page re-rendered, so refresh it
  # before resolving the password field.
  "${AB[@]}" snapshot -i >"$snapshot" 2>/dev/null || true
fi
if ! ("${AB[@]}" fill '[data-qa="applicant-login-input-password"]' "$HH_PASSWORD" >/dev/null 2>&1 \
  || "${AB[@]}" fill '[data-qa="login-input-password"]' "$HH_PASSWORD" >/dev/null 2>&1 \
  || "${AB[@]}" fill 'input[type="password"]' "$HH_PASSWORD" >/dev/null 2>&1); then
  # Step 2 renders the password as a bare bullet `textbox` with no data-qa and no
  # type=password in the a11y tree, so the selectors above miss it. Fall back to
  # clicking the textbox by its snapshot ref, then to a generic visible input.
  PW_REF="$(grep -oE 'textbox \[ref=e[0-9]+\]' "$snapshot" | head -1 | grep -oE 'e[0-9]+' || true)"
  if [[ -n "$PW_REF" ]] && "${AB[@]}" click "@$PW_REF" >/dev/null 2>&1; then
    "${AB[@]}" type "$HH_PASSWORD" >/dev/null 2>&1 || true
  fi
  if ! grep -q '•••' <("${AB[@]}" snapshot -i 2>/dev/null); then
    keep_auth_evidence "password_field_unavailable"
    echo "HH_PASSWORD_FIELD_UNAVAILABLE" >&2
    exit 2
  fi
fi
if ! ("${AB[@]}" click '[data-qa="submit-button"]' >/dev/null 2>&1 \
  || "${AB[@]}" click '[data-qa="account-login-submit"]' >/dev/null 2>&1 \
  || "${AB[@]}" find role button click --name "Войти" --exact >/dev/null 2>&1); then
  keep_auth_evidence "password_submit_unavailable"
  echo "HH_PASSWORD_SUBMIT_UNAVAILABLE" >&2
  exit 2
fi
"${AB[@]}" wait 5000 >/dev/null

if ! open_favorites || ! is_authenticated_favorites; then
  keep_auth_evidence "login_not_completed"
  echo "HH_LOGIN_NOT_COMPLETED" >&2
  exit 2
fi
echo "HH_LOGIN_RESTORED"
