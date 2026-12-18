# Login Flow Blocker Pattern (2026-07-24)

## Session context

Vacancy: 135546816 (User Acquisition Manager / Media Buyer, Йоко Технологии)
Browser state: NOT logged into HH.ru
Resume to use: cmo
Experiment: with_cl (50/50 flip → 0)

## What happened

1. Clicked "Откликнуться" on vacancy page → redirected to `https://hh.ru/account/login`
2. Email `{{HH_EMAIL}}` was pre-filled
3. Tried two paths:
   - **Path A (password):** Clicked "Войти с паролем" → password textbox appeared → no password known
   - **Path B (code):** Clicked "Войти по коду" → page showed "Введите код из письма" with textbox → code was sent to Gmail but couldn't be retrieved
4. **Email access blocked:** No method to read Gmail inbox was available:
   - `himalaya` CLI not installed (and `curl | sh` blocked by tirith; no cargo/brew available)
   - `google-workspace` skill not set up (no OAuth token)
   - Python `imaplib` available but requires Gmail App Password (not configured)

## Result

Application blocked — reported to user with two options:
- Option A: Provide HH.ru password
- Option B: Provide the login code from email

## What was still completed despite the blocker

1. ✅ Drive sync — profile data fetched successfully
2. ✅ Vacancy read — full text extracted via browser_snapshot
3. ✅ Cover letter written & verified — 452 chars, all 10 checks passed
4. ✅ CL saved to `/tmp/cl_135546816.txt` (vacancy-unique filename)

## Key takeaways

- **Always check browser auth state before starting the response flow.** If "Войти" is visible in the nav bar, the browser is not logged in.
- **The login page flow is consistent:** email prefilled → password OR code → redirect to backurl.
- **No email access = blocker.** `himalaya` or `google-workspace` must be set up for code-based login to work.
- **Password login is the simpler path** — one textbox, one click, no email dependency.