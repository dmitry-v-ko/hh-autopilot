# SPA Routing Timeout After Multiple Vacancy Page Navigations

## Pattern

After navigating to ~3 individual vacancy pages in the browser, returning to `https://hh.ru/` may time out with `Operation timed out. The page may still be loading or the element may not exist.`, even though:
- Individual vacancy pages continue to load fine (before the timeout starts)
- `https://example.com/` loads fine (confirming the browser session is alive)
- The timeout persists across 3+ retries
- The example.com DDoS-Guard detour does NOT help (this is not a DDoS-Guard challenge)

## Diagnosis

The error message `Operation timed out. The page may still be loading...` vs `CDP command timed out: Page.navigate`:

- `Operation timed out` = the page loaded at the TCP level but a resource/Script timed out (SPA routing exhaustion). The page may render partially.
- `CDP command timed out: Page.navigate` = connection-level block. The response URL bypass also fails.

## Root Cause

HH.ru is a React SPA. After navigating consecutively through several vacancy pages, the SPA's routing state accumulates memory leaks, stale subscriptions, or resource fetch limits. Returning to the root `/` triggers a full router remount that times out waiting for stale async resources.

## Impact

- **For You second pass is lost** — the dynamic tab widget's IDs are not extracted
- **No recovery within the same cron session** — retrying is wasted time
- **Existing curl/search data is safe** — all search pages were fetched before the browser broke
- **Auto-apply is safe** — individual vacancy/response pages can still be navigated via response URL at this point

## Mitigation

1. **Prioritize Homepage work early** — do both For You passes (first + second) BEFORE any individual vacancy page reviews. The SPA timeout accumulates per navigation, not per page load time.
   - Revised order: browser homepage → For You pass 1 → Remote work tab → For You pass 2 (immediately, no delay) → individual vacancy reviews → auto-apply
2. **Accept the gap** — if For You pass 2 is missed, document it as "For You 2nd pass: browser SPA timeout, skipped" in the report. The missing IDs will surface in the next cron cycle.
3. **Do NOT attempt the example.com detour** — this is an SPA routing issue, not a DDoS-Guard challenge. The detour wastes 10s and doesn't help.

## Confirmed Cases

| Date | Cycle | Vacancies Reviewed | Recovery |
|------|-------|--------------------|----------|
| 2026-07-18 18:00 CET | Weekend 18:00 | 3 | Failed after 3 retries + example.com detour. Skipped. |
