#!/usr/bin/env bash
dbg(){ echo "$(date -u +%H:%M:%S) $$ $*" >>/tmp/pf_debug.log; }
# Canonical low-context preflight: leave one nonterminal Favorite open.
set -euo pipefail

readonly ROOT=/data/.hermes/profiles/orchestrator
export HOME="$ROOT/home"
unset AGENT_BROWSER_SOCKET_DIR
readonly LEASE_HELPER="$ROOT/scripts/hh_browser_lease.py"
export HH_BROWSER_PROFILE="$ROOT/.chrome-hh-apply"
export HH_BROWSER_SESSION="hermes-hh-apply"
export HH_BROWSER_LEASE_STATE="/tmp/hermes-hh-browser-lease-apply.json"
export HH_BROWSER_LEASE_LOCK="/tmp/hermes-hh-browser-lease-apply.lock"
AB=(/usr/local/bin/agent-browser --profile "$HH_BROWSER_PROFILE")
readonly LEDGER="$ROOT/application-log.json"
readonly LEDGER_PREV="$ROOT/application-log.json.prev"
readonly LEDGER_WATERMARK="$ROOT/application-log.json.max-count"
readonly RAW=/tmp/hh_favorites_preflight.txt
readonly DETAIL=/tmp/hh_selected_favorite.txt
readonly APPLY_JOB_ID=3be8b015c70f

verify_ledger_integrity() {
  python3 - "$LEDGER" "$LEDGER_PREV" "$LEDGER_WATERMARK" "$ROOT/backups" <<'PY'
import fcntl
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

ledger, previous, watermark_path, backup_dir = map(Path, sys.argv[1:])
lock_path = ledger.with_name(ledger.name + ".lock")


def count(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    rows = data.get("applications", data if isinstance(data, list) else None)
    if not isinstance(rows, list):
        raise ValueError(f"invalid ledger shape: {path}")
    return len(rows)


lock_path.parent.mkdir(parents=True, exist_ok=True)
with lock_path.open("a+", encoding="utf-8") as lock:
    fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
    current = count(ledger)
    try:
        watermark = int(watermark_path.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        watermark = current
        watermark_path.write_text(f"{watermark}\n", encoding="utf-8")
    if current < watermark:
        previous_count = count(previous)
        if previous_count < watermark:
            raise SystemExit(
                f"APPLICATION_LEDGER_SHRANK current={current} watermark={watermark} "
                f"previous={previous_count}; operator recovery required"
            )
        backup_dir.mkdir(parents=True, exist_ok=True)
        damaged = backup_dir / (
            "application-log.damaged-preflight-"
            + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            + ".json"
        )
        shutil.copy2(ledger, damaged)
        with tempfile.NamedTemporaryFile("wb", dir=ledger.parent, prefix=ledger.name + ".", delete=False) as handle:
            handle.write(previous.read_bytes())
            handle.flush()
            os.fsync(handle.fileno())
            temp_name = handle.name
        os.replace(temp_name, ledger)
        print(f"APPLICATION_LEDGER_RECOVERED count={previous_count} damaged={damaged}")
    else:
        print(f"APPLICATION_LEDGER_OK count={current} watermark={watermark}")
    fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
PY
}

# The apply agent must not infer its own model from prompt wording or from the
# discovery job. Verify the configured routing policy before browser work;
# inherited routing lets Hermes select the profile model and fallback.
MODEL_ROUTING_VERIFIED="$(python3 - "$ROOT/cron/jobs.json" "$APPLY_JOB_ID" <<'PY'
import json
import sys

jobs_doc = json.load(open(sys.argv[1], encoding="utf-8"))
jobs = jobs_doc.get("jobs", jobs_doc) if isinstance(jobs_doc, dict) else jobs_doc
job = next((item for item in jobs if item.get("id") == sys.argv[2]), None)
if job is None:
    raise SystemExit("APPLY_MODEL_ROUTING_ERROR job_missing")
if not any(str(job.get(k) or "").strip() for k in ("provider", "model", "base_url")):
    print("MODEL_ROUTING_VERIFIED mode=inherited source=profile fallback=profile")
    raise SystemExit(0)
provider = str(job.get("provider") or "")
model = str(job.get("model") or "")
allowed_routes = {
    ("ollama-cloud", "deepseek-v4-pro:0813"),
    ("openrouter", "deepseek/deepseek-v4-pro-0813"),
    # Credit-safe named OpenRouter route. Its config injects an explicit
    # max_tokens cap so OpenRouter does not reserve the model's full 131k
    # output window and reject otherwise affordable requests with HTTP 402.
    ("openrouter-hh", "deepseek/deepseek-v4-pro-0813"),
}
if (provider, model) not in allowed_routes:
    raise SystemExit(
        f"APPLY_MODEL_ROUTING_ERROR provider={provider or 'unset'} model={model or 'unset'}"
    )
print(f"MODEL_ROUTING_VERIFIED provider={provider} model={model}")
PY
)"
printf '%s\n' "$MODEL_ROUTING_VERIFIED"

close_idle_discovery_browser() {
  (
    export HH_BROWSER_PROFILE="$ROOT/.chrome-hh-discovery"
    export HH_BROWSER_SESSION="hermes-hh-discovery"
    export HH_BROWSER_LEASE_STATE="/tmp/hermes-hh-browser-lease-discovery.json"
    export HH_BROWSER_LEASE_LOCK="/tmp/hermes-hh-browser-lease-discovery.lock"
    local token proc_dir executable item session found=false
    token="$(python3 "$LEASE_HELPER" acquire apply-idle-discovery-cleanup --ttl 60 --max-commands 3 2>/dev/null)" || exit 0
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
      case "$session" in
        hermes-hh-discovery|hermes-hh-disco)
          found=true
          break
          ;;
      esac
    done
    [[ "$found" == true ]] || exit 0
    /usr/local/bin/agent-browser --profile "$HH_BROWSER_PROFILE" close >/dev/null 2>&1 || true
  )
}

# Discovery runs every 30 minutes but its Chromium tree costs roughly 360
# cgroup tasks. Close it once its own lease is free so apply retains safe PID
# headroom; an active discovery lease makes this cleanup a no-op.
close_idle_discovery_browser

# The audit ledger is append-only. Abort or restore from the last atomic copy
# before reconciliation if an LLM run ever truncated it directly.
verify_ledger_integrity

# Contention, not breakage: the browser is one, and chats/discovery/forms hold
# the same lease for tens of seconds right on the :00 and :30 tick. A single
# instant try made apply lose six slots in a row (05.12: 08:00-10:30 all
# DEFERRED) while nothing was actually wrong. Wait out short holders.
# A previous slot can leave a 1h lease behind when its agent never started.
reaper_out="$(python3 "$ROOT/scripts/hh_lease_reaper.py" 2>>/tmp/pf_lease.err || true)"
[[ -n "$reaper_out" ]] && dbg "REAPER $reaper_out"
lease_token=""
for attempt in $(seq 1 12); do
  if lease_token="$(python3 "$LEASE_HELPER" acquire apply --ttl 300 --max-commands 500 2>>/tmp/pf_lease.err)"; then
    [[ -n "$lease_token" ]] && break
  fi
  lease_token=""
  holder="$(python3 "$LEASE_HELPER" status 2>&1 | tr '\n' ' ')"
  dbg "LEASE_WAIT attempt=$attempt $holder"
  [[ "$attempt" -lt 12 ]] && sleep 8
done
if [[ -z "$lease_token" ]]; then
  dbg "DEFERRED lease_busy $(python3 "$LEASE_HELPER" status 2>&1 | tr '\n' ' ')"
  echo "DEFERRED_BROWSER_BUSY"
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

# Dedup against live HH before any card is opened. One fetch of the responses
# page replaces N card opens that would each end in «Откликнуться другим
# резюме» (INTENT hh-apply, `no_repeats`: 23 of 38 attempts in Nov 2026).
# Non-fatal: without a fresh set the run behaves exactly as before. Runs first,
# right after the lease, so the extra ~30s never eats the lease TTL.
live_rc=0
timeout 300 python3 "$ROOT/scripts/hh_applied_ids_live.py" >/tmp/hh_applied_live.out 2>&1 || live_rc=$?
if [[ "$live_rc" -eq 0 ]]; then
  cat /tmp/hh_applied_live.out
else
  echo "HH_APPLIED_LIVE_NONFATAL rc=$live_rc" >&2
fi

browser_open() {
  local url="$1" attempt cur
  for attempt in 1 2 3; do
    cur="$("${AB[@]}" get url 2>/dev/null || true)"
    [[ "$cur" == "$url" ]] && return 0
    "${AB[@]}" open "$url" >/dev/null && return 0
    sleep 2
  done
  return 1
}

browser_snapshot() {
  local target="$1" attempt
  for attempt in 1 2 3; do
    "${AB[@]}" snapshot -i >"$target" && return 0
    sleep 2
  done
  return 1
}

validate_favorites_page() {
  local cur
  cur="$("${AB[@]}" get url 2>/dev/null || true)"
  [[ "$cur" == "https://hh.ru/applicant/favorite_vacancies"* || "$cur" == "https://hh.ru/applicant/favorites?tab=vacancies"* ]] || {
    echo "HH_FAVORITES_INVALID_URL url=$cur" >&2
    return 1
  }
  if grep -qiE 'Войти с.?паролем|Log in|Sign in|button "Дальше"|button "Continue"|textbox ".*(Почта|Телефон|Email|Phone)' "$RAW"; then
    echo "HH_FAVORITES_LOGIN_PAGE" >&2
    return 1
  fi
  grep -qiE 'heading "(Selected vacancies|Избранные вакансии|Отобранные вакансии)"|link "(Resume and profile|Резюме и профиль)|link "Избранное"' "$RAW" || {
    echo "HH_FAVORITES_UNVERIFIED" >&2
    return 1
  }
}

# A captcha is a session-level risk state, not a per-vacancy one: after one
# captcha the next attempt is challenged 48% of the time, after two in a row
# 61%, against a 5% baseline. Feeding a hot window wastes slots *and* keeps the
# score up, so the whole apply path goes quiet for a cooldown instead.
captcha_decision="$(python3 "$ROOT/scripts/hh_captcha_gate.py")" || captcha_rc=$?
captcha_rc=${captcha_rc:-0}
if [[ "$captcha_rc" -eq 20 ]]; then
  echo "$captcha_decision"
  echo '{"wakeAgent":false}'
  exit 0
fi
case "$captcha_decision" in
  *ROTATE_SESSION*)
    # A fresh Chromium session with a new anti-bot token is what ended the
    # 2026-11-21 captcha window: after the 13:00 session the next six submits
    # went through. Rotate once before resuming after a captcha streak.
    /usr/local/bin/agent-browser --profile "$HH_BROWSER_PROFILE" close >/dev/null 2>&1 || true
    echo "HH_SESSION_ROTATED"
    ;;
esac
echo "HH_CAPTCHA_GATE $captcha_decision"

"$ROOT/scripts/hh-session-watchdog.sh"
# Cleanup is bookkeeping: a Favorite that resists being unfavorited keeps its
# terminal ledger row, so it is never applied to again and the next pass retries
# it. Under `set -e` a single stubborn star used to abort the whole slot and
# starve every application, so a cleanup failure only warns.
"$ROOT/scripts/hh_reconcile_favorites.py" --apply --use-current-lease >/tmp/hh_reconcile_preflight.out 2>/tmp/hh_reconcile_preflight.err || {
  rc=$?
  echo "HH_RECONCILE_NONFATAL rc=$rc" >&2
  grep -hE 'UNFAVORITE_FAILED|HH_FAVORITES_CLEANUP' /tmp/hh_reconcile_preflight.out /tmp/hh_reconcile_preflight.err >&2 || true
}
# Selection is newest-first, so a Favorite that has fallen far behind the head
# is never reached again and would sit in the list forever. Expire it instead of
# applying to a month-old vacancy: the audit row makes it terminal, and the next
# reconcile pass removes it from native Favorites.
python3 "$ROOT/scripts/hh_expire_stale_favorites.py" --apply >/tmp/hh_stale_expire.out 2>&1 || true
DRIVE_MARKER=/tmp/hh_drive_sync.ok
DRIVE_SUMMARY=/tmp/cv_share/profile/context/summary.md
if [[ ! -s "$DRIVE_SUMMARY" || ! -f "$DRIVE_MARKER" ]] \
  || find "$DRIVE_MARKER" -mmin +30 -print -quit | grep -q .; then
  timeout 90 python3 "$ROOT/scripts/clean_drive_sync.py" >/tmp/hh_drive_sync.out 2>&1
  grep -q 'fail=0' /tmp/hh_drive_sync.out
  touch "$DRIVE_MARKER"
fi

is_terminal() {
  python3 - "$LEDGER" "$1" "$ROOT/state/hh_applied_ids_live.json" <<'PY'
import json, sys
from datetime import datetime, timezone, timedelta

# An anti-bot captcha on submit is transport, so the vacancy stays `retry` and
# keeps its place at the head of Favorites. Without a cooldown that one
# vacancy consumes every apply slot and the rest of the queue is never
# reached. The cooldown escalates: a vacancy that keeps failing gets parked
# for days instead of eating a slot every six hours, because the queue only
# stays healthy while slots go to fresh vacancies.
RETRY_ATTEMPT_LIMIT = 2
RETRY_LADDER = ((3, timedelta(hours=24)), (4, timedelta(hours=72)))


def retry_cooldown(attempts: int) -> timedelta:
    for threshold, cooldown in sorted(RETRY_LADDER, reverse=True):
        if attempts >= threshold:
            return cooldown
    return timedelta(hours=6)

try:
    rows = json.load(open(sys.argv[1], encoding="utf-8")).get("applications", [])
except Exception:
    rows = []
vacancy_id = sys.argv[2]
# Live HH knows about responses this ledger never saw: a Favorite starred while the
# account had already answered that vacancy with another resume cost 23 of 38
# attempts between 2026-11-22 and 2026-12-02 (INTENT hh-apply, `no_repeats`).
# hh_applied_ids_live.py refreshes that set from the responses page once per run,
# so the card is skipped here — before it is opened, not after.
try:
    live = {str(item) for item in
            json.load(open(sys.argv[3], encoding="utf-8")).get("ids", [])}
except Exception:
    live = set()
if vacancy_id in live:
    print(f"LIVE_APPLIED_SKIP id={vacancy_id}", file=sys.stderr)
    raise SystemExit(0)
matches = [(index, row) for index, row in enumerate(rows)
           if str(row.get("vacancy_id") or "") == vacancy_id]
if matches:
    _, row = max(matches, key=lambda item: (str(item[1].get("timestamp") or ""), item[0]))
    status = str(row.get("status") or "")
    reason = str(row.get("reason") or row.get("blocked_reason") or row.get("block_reason") or "")
    # An unconfirmed submitted row is still not enough to skip a native Favorite:
    # the live card/detail page below must confirm the response.  This repairs
    # historical false positives instead of hiding them forever.
    if status in {"skipped", "already_applied_on_hh"}:
        raise SystemExit(0)
    if status == "blocked" and reason != "resume_visibility_hidden":
        raise SystemExit(0)
    if status == "retry":
        attempts = 0
        last_seen = ""
        for _, item in matches:
            if str(item.get("status") or "") == "retry":
                attempts += 1
                stamp = str(item.get("timestamp") or "")
                if stamp > last_seen:
                    last_seen = stamp
        if attempts >= RETRY_ATTEMPT_LIMIT and last_seen:
            try:
                seen_at = datetime.fromisoformat(last_seen.replace("Z", "+00:00"))
            except ValueError:
                seen_at = None
            if seen_at is not None:
                if seen_at.tzinfo is None:
                    seen_at = seen_at.replace(tzinfo=timezone.utc)
                if datetime.now(timezone.utc) - seen_at < retry_cooldown(attempts):
                    print(f"RETRY_COOLDOWN_PARKED id={vacancy_id} attempts={attempts} last={last_seen}", file=sys.stderr)
                    raise SystemExit(0)
raise SystemExit(1)
PY
}

candidates() {
  "${AB[@]}" eval 'JSON.stringify(Array.from(document.querySelectorAll("a")).filter(a=>/^https:\/\/hh\.ru\/vacancy\/[0-9]+/.test(a.href)).map(a=>({title:a.innerText.trim(),url:a.href})))' |
  python3 -c 'import json,re,sys
raw=sys.stdin.read().strip()
try:
 rows=json.loads(raw)
 if isinstance(rows,str): rows=json.loads(rows)
except Exception: rows=[]
seen=set()
for row in rows:
 url=str(row.get("url","")); m=re.search(r"/vacancy/(\d+)",url)
 if not m or m.group(1) in seen: continue
 seen.add(m.group(1)); title=" ".join(str(row.get("title","")).split())
 print(m.group(1)+"\t"+title+"\t"+url)'
}

favorite_pages() {
  "${AB[@]}" eval '(()=>{const here=new URL(location.href);const nums=[...document.querySelectorAll("a[href*=\"page=\"]")].map(a=>Number(new URL(a.href).searchParams.get("page"))).filter(Number.isFinite);const max=Math.max(0,...nums);return JSON.stringify(Array.from({length:max+1},(_,i)=>{const u=new URL(here);if(i)u.searchParams.set("page",String(i));else u.searchParams.delete("page");return u.href}))})()' |
  python3 -c 'import json,sys
raw=sys.stdin.read().strip()
try:
 rows=json.loads(raw)
 if isinstance(rows,str): rows=json.loads(rows)
except Exception: rows=[]
for url in rows: print(url)'
}

browser_open "https://hh.ru/applicant/favorites?tab=vacancies"
browser_snapshot "$RAW"
validate_favorites_page
PAGES="$(favorite_pages)"
[[ -n "$PAGES" ]] || PAGES="https://hh.ru/applicant/favorites?tab=vacancies"

while IFS= read -r page_url; do
  [[ -n "$page_url" ]] || continue
  browser_open "$page_url"
  browser_snapshot "$RAW"
  validate_favorites_page
  while IFS=$'\t' read -r id title url; do
    [[ -n "$id" ]] || continue
    if ! is_terminal "$id"; then
      browser_open "$url"
      browser_snapshot "$DETAIL"
      if grep -qiE 'button "(Apply with another resume|Откликнуться другим резюме)"|You have applied|Вы откликнулись' "$DETAIL"; then
        python3 "$ROOT/skills/hh-job-search/hh-apply/scripts/audit_log.py" --json "$(python3 - "$id" "$title" "$url" <<'PY'
import json,sys
print(json.dumps({"vacancy_id":sys.argv[1],"title":sys.argv[2],"vacancy_url":sys.argv[3],"status":"already_applied_on_hh","submission_confirmed":False,"reason":"live_hh_apply_with_another_resume"}))
PY
)"
        continue
      fi
      if grep -qiE 'The vacancy is archived|Vacancy has been archived|Вакансия (в архиве|перемещена в архив)' "$DETAIL"; then
        python3 "$ROOT/skills/hh-job-search/hh-apply/scripts/audit_log.py" --json "$(python3 - "$id" "$title" "$url" <<'PY'
import json,sys
print(json.dumps({"vacancy_id":sys.argv[1],"title":sys.argv[2],"vacancy_url":sys.argv[3],"status":"skipped","submission_confirmed":False,"reason":"live_hh_archived"}))
PY
)"
        continue
      fi
      # Cover-letter drafts are ephemeral per attempt. Remove a stale file so
      # a retry can create and verify fresh content without an overwrite guard.
      rm -f "/tmp/cl_${id}.txt"
      python3 "$ROOT/scripts/hh_apply_context.py" "$id" "$title" "$url" >/tmp/hh_apply_context_build.out
      RESPOND_REF="$(awk '/heading ".*" \[level=1/{seen=1;next} seen && /button ".*" \[ref=/{if (match($0,/\[ref=[^]]+\]/)) {print substr($0,RSTART+5,RLENGTH-6); exit}}' "$DETAIL")"
      RESPOND_URL="$("${AB[@]}" eval 'JSON.stringify(([...document.querySelectorAll("a[data-qa=vacancy-response-link-top]")].find(element=>element.offsetParent!==null)||{}).href||"")' | python3 -c 'import json,sys; value=json.loads(sys.stdin.read()); print(json.loads(value) if isinstance(value,str) and value.startswith("\"") else value)')"
      [[ -n "$RESPOND_REF" ]]
      [[ "$RESPOND_URL" == https://hh.ru/applicant/vacancy_response* ]]
      printf 'CONTEXT_READY path=/tmp/hh_apply_context.txt\n'
      printf 'PREFLIGHT_OK drive=ok\nSELECTED id=%s title=%s url=%s\nRESPOND_BUTTON_REF=@%s\n' "$id" "$title" "$url" "$RESPOND_REF"
      printf 'RESPOND_URL=%s\n' "$RESPOND_URL"
      # Pro model calls can spend well over ten minutes drafting and validating
      # a cover letter between browser commands. Keep the workflow lease alive
      # for the whole run; command consumption still refreshes this deadline.
      python3 "$LEASE_HELPER" set-budget "$lease_token" 80 --ttl 3600
      dbg "INTERACTIVE id=$id"
      printf 'LEASE_READY owner=apply budget=80 release_command="HH_BROWSER_LEASE_STATE=/tmp/hermes-hh-browser-lease-apply.json HH_BROWSER_LEASE_LOCK=/tmp/hermes-hh-browser-lease-apply.lock python3 /data/.hermes/profiles/orchestrator/scripts/hh_browser_lease.py release-active"\nINTERACTIVE\n'
      grep -E 'heading "|button "|textbox|combobox|radio|checkbox|link "' "$DETAIL" | head -n 45 || true
      keep_lease=true
      exit 0
    fi
  done < <(candidates)
done <<<"$PAGES"

dbg "NO_ACTIONABLE"
echo "NO_ACTIONABLE_FAVORITE authenticated_scan=ok"
echo '{"wakeAgent":false}'
