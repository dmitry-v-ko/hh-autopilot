---
name: hh-favorites-apply
description: One verified automatic HH Favorites application per run.
---

# HH Favorites apply

Use only `hh-runtime` and `hh-apply`. The scheduler already runs canonical preflight, acquires the shared HH lease as apply and syncs Drive. Use its selected vacancy and bounded evidence pack; do not run preflight yourself, inspect history, reread Drive files, inspect the browser wrapper, or call `agent-browser --help`. Every browser command must include `--profile /data/.hermes/profiles/orchestrator/.chrome-hh-apply`; never call bare `agent-browser`. The canonical wrapper consumes the active apply lease automatically.

The discovery scorer already decided that the selected Favorite is eligible. Do not re-score it or deliberate about whether to apply. A vacancy requirement that is absent from the evidence pack is not by itself a content block: write a truthful letter from the available adjacent evidence and do not claim the missing requirement. Block only when the actual HH response form requires an answer that cannot be supplied truthfully.

The generic HH text "To apply, you must answer a few questions from the employer" does not prove that questions exist. If the response form has no textbox, radio, checkbox, select, or other answer control beyond resume, cover letter, and submit, record `employer_questions=none` and continue. Never reinterpret vacancy-description requirements as response-form questions.

Open the exact preflight `RESPOND_URL` once with the canonical apply profile; this is more stable than accessibility refs that can shift after a re-render. Do not click `RESPOND_BUTTON_REF` first and never repeat Respond clicks. The warning `--profile ignored: daemon already running` is expected and is not a failure. Never inspect or kill processes, close the browser, delete daemon/socket/Singleton files, create a temporary profile, or rerun the watchdog. On the first actual browser transport/session inconsistency, audit `retry`, use the exact preflight `release_command` printed by preflight and stop. Answer every truthful Drive-backed question automatically. Matrix is only for a real content/user-input block. Produce exactly one terminal result, then use the exact preflight `release_command`; blocked results are recorded and the next cron run advances to the next Favorite. If execution ends unexpectedly, the lease expires automatically.

Submit hygiene: HH scores the submit request, not the vacancy — the page needs a beat before the form is trusted. After `RESPOND_URL` opens, wait for the form to settle (`wait 2500`), fill the cover letter, scroll the form once, wait again (`wait 1500`), and only then press submit. Never submit in the first seconds after the page appears, and never re-press submit in the same run: a second click on a captcha-challenged form raises the session risk score. `HH_CAPTCHA_QUIET ...` in preflight output means the previous attempt was captcha-challenged and the session is deliberately resting — there is nothing to do. `HH_SESSION_ROTATED` means the browser was restarted because the anti-bot token was stale; that is the intended recovery, not an error.

Archived vacancies are not work: a Favorite card that reads "Вакансия в архиве" or "The vacancy is archived" is dead on HH — no response form exists for it. Never open it, never write a letter for it, never spend a run slot on it: skip it and take the next Favorite. The reconcile sweep removes its like automatically (`terminal_archived`), so do not click stars yourself and do not try to clean it by hand.

The same holds for a vacancy the account has already answered — often with another resume, so the ledger never saw it. Preflight now refreshes that set once per run (`APPLIED_LIVE_FETCH ok …` from `scripts/hh_applied_ids_live.py`) and skips those Favorites before any card is opened: a `LIVE_APPLIED_SKIP id=…` line on stderr is a normal, successful dedupe, not an error. Do not open such a card to "check", do not write a ledger row for it, and do not treat a run that only prints skips as a failure — the next Favorite is the work.

`MODEL_ROUTING_VERIFIED` confirms the configured routing policy, not the
identity of the model actually serving the run. `mode=inherited` means Hermes
uses the active profile's main model and fallback chain. Write and validate
mandatory cover letters with that model; Pro is not required for inherited
routing. Explicit approved Pro pins remain supported. Never infer model
identity from prompt text or self-reporting. If the verification line is
absent, stop before browser interaction and report
`APPLY_MODEL_ROUTING_UNVERIFIED` as a technical retry.
