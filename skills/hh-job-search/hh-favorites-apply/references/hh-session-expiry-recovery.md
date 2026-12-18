# HH Session Expiry & Recovery

## Observed pattern

browser-use Recruter profile (`d2c8a6e2-be8e-4cba-bed1-7d10efa7fbc4`) loses HH.ru login session between cron runs. A session active at 09:00 CET was lost by 20:44 CET the same day.

**Evidence (2026-07-08 run):** `browser_navigate` to the favorites page returned a snapshot showing the login form with `button "Войти" [ref=e15]` and phone/email input fields. No user menu visible.

## Detection

Before any HH flow, check session state via `browser_navigate` snapshot:

**Signed-in signal:** Snapshot contains user menu items: "Resume and profile", "Applications", "Chats" — no "Войти" button in the nav bar.

**Not-signed-in signal:** Snapshot shows login form (phone/email input field with "+7", "Войти" button, "Создать резюме" button, password login option).

**⚠️ Do NOT use `browser_console(expression=...)` with `document.cookie` to check session.** The orchestrator's `browser.allow_unsafe_evaluate` is set to `false` by default, blocking any expression accessing `document.cookie`. The call fails with: `Blocked: browser_console(expression=...) tried to use sensitive browser JavaScript primitive (document.cookie)`.

## When session is lost

1. **No HH password available in secrets/env** — the email is known (`{{HH_EMAIL}}`), but the password was never stored in any accessible config, env var, or auth store.
2. **Cannot re-authenticate** — skip all HH operations (favorites, messages, applications).
3. **Report** the lost session in the cron output so Candidate knows to log in manually in the browser to restore it.

## Recovery

### Auto-recovery (preferred)
Run the watchdog script:
```bash
bash /data/.hermes/profiles/orchestrator/scripts/hh-session-watchdog.sh
```
Exit codes:
- **0**: session alive, ready for browser work
- **1**: re-login succeeded (watchdog handled "Войти с паролем")
- **2**: cannot recover — HH forces verification code / CAPTCHA
- **3**: container restart needed — PIDs exhausted

### If watchdog returns exit 2
Try **one more time** after 30 seconds. HH sometimes drops the code requirement on retry.

### When all auto-recovery fails
- Report "HH session recovery failed" in cron output
- Candidate may need to log in manually via a browser session
- The persistent session file at `~/.agent-browser/sessions/hh-persistent-hh.json` survives container restarts

## Auto-login specifics (never verification code)

Always:
1. Click "Войти с паролем" (not "Дальше" which sends code to phone)
2. Use email + password
3. If HH still shows code input → retry fresh login page after 30s

If HH sends verification code despite "Войти с паролем" → the IP/device fingerprint triggered it. Only fix: login from a different browser fingerprint or wait.