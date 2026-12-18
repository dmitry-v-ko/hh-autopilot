# HH Session Watchdog — Fixes (2026-08-18)

## Bug 1: Playwright selectors in agent-browser CLI

**The problem:** `hh-session-watchdog.sh` used `button:has-text('Почта')`, `button:has-text('Войти с паролем')`, `button:has-text('Войти')` — these are Playwright/Cypress pseudo-selectors. agent-browser CLI does NOT support them.

**Evidence:** Every call silently returned:
```
✗ Element not found. Verify the selector is correct and the element exists in the DOM.
```
All masked by `|| true`, so the script thought "login failed" and never actually clicked anything.

**The fix:** Replaced all `$AB click "button:has-text(...)"` with `$AB eval` JavaScript that:
1. Uses `document.querySelectorAll('button, a, [role=button]')` to find all clickable elements
2. Filters by `textContent.includes('...')` to find the right button
3. Dispatches PointerEvent + MouseEvent chain (same as the apply flow)

**File:** `/data/.hermes/profiles/orchestrator/scripts/hh-session-watchdog.sh` (lines 80-101)

## Bug 2: PID threshold killing the Chrome daemon

**The problem:** The watchdog checked for FREE_PIDS < 400 and killed ALL Chrome processes when triggered. A single Chrome instance (agent-browser daemon) uses ~350 PIDs (renderer, GPU, utility, crashpad, etc.). So the watchdog was killing its own daemon — along with the live HH session.

**The fix:** Threshold lowered from 400 to 50 (only triggers when truly critical), and only zombie/defunct processes are killed, not live Chrome.

**File:** `/data/.hermes/profiles/orchestrator/scripts/hh-session-watchdog.sh` (lines 36-45)

## Result

After both fixes: the watchdog correctly detects a live session and exits with STATUS=OK. When the session is actually dead, it attempts login via JS eval (which works).

## Remaining issue

The container PID limit (1000) is near the ceiling (888/1000 used by Chrome). If the agent-browser daemon needs to spawn more processes, it may hit the limit. To fully fix: increase container PID limit on Railway, or reduce Chrome's thread count.