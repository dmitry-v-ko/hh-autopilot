---
name: hh-runtime
description: Runtime SSOT for HH.ru automation.
---

# HH Runtime SSOT

## Canonical path
cron -> run lease -> Drive sync -> hh-session-watchdog.sh -> persistent Chrome profile -> discovery/apply -> application-log.json -> report

## Canonical resources
- Discovery config: /data/.hermes/profiles/orchestrator/skills/hh-job-search/config.yaml.
- Credentials: /data/.hermes/profiles/orchestrator/.env (HH_EMAIL, HH_PASSWORD).
- Discovery browser profile: /data/.hermes/profiles/orchestrator/.chrome-hh-discovery.
- Apply browser profile: /data/.hermes/profiles/orchestrator/.chrome-hh-apply.
- Both paths are compatibility symlinks to /data/.hermes/profiles/orchestrator/.chrome-hh. Keep using the workflow alias so the wrapper verifies lease ownership.
- Browser lease: /data/.hermes/profiles/orchestrator/scripts/hh_browser_lease.py.
- Session preflight: /data/.hermes/profiles/orchestrator/scripts/hh-session-watchdog.sh.
- Application ledger: /data/.hermes/profiles/orchestrator/application-log.json through hh-apply/scripts/audit_log.py.
- Pending user decisions: /data/.hermes/profiles/orchestrator/state/hh_pending_asks.json.

## Execution rules
1. Each scheduler preflight acquires the shared complete-run lease for its workflow. The canonical wrapper selects that lease from the profile path and consumes it automatically; no token is transported into the model process. Use the exact `release_command` printed by preflight after the terminal report.
2. Discovery uses Flash to score compact vacancy records from every configured source, then saves qualifying vacancies to HH Favorites.
3. Apply uses the profile main model and fallback chain and processes exactly one Favorites vacancy per cron invocation. It exits after one terminal result.
4. Every run starts with the watchdog. Discovery and apply share one persistent cookie store and the hermes-hh-shared daemon.
5. Live HH status decides whether a vacancy is applied or already favorited. The ledger is only idempotency/audit evidence.
6. Send only targeted browser JSON and relevant Drive excerpts to the model. Never pass a full page snapshot, old browser transcript, whole Drive document, or a batch of vacancies to the apply flow.
7. A required unanswered field is pending user input. Browser/tool failures are retryable and must never be recorded as terminal content blocks.
7a. `state/hh_pending_asks.json` is ONLY for a fact Candidate alone can supply (salary expectation, military registration, a practical-task answer). Never append captcha, SMS/phone gate, transport/navigation failure, timeout, or profile-mismatch rows there — captcha and transport go to the ledger as `retry`, mismatches go to `state/hh_rejected_ids.txt`. Anything else turns the queue into an unread graveyard and hides the real asks.
7a-bis. **Look the fact up before asking.** Salary, military registration, credit card, notice period and similar owner facts live in the SSOT: `/data/.hermes/shared/profile/facts.json` (`expectation.salary.policy`, `expectation.salary.numbers`, `expectation.payment.crypto`) and `profile/context/application_data.md` §«Желаемый уровень зарплаты». If the fact is there, answer the form from it and apply — never open an ask for it. Current floor: от {{SALARY_FLOOR_RUB}} либо от {{SALARY_FLOOR_USD}}; фикс — база, бонус — по результату.
7a-ter. A stale `/tmp/cv_share` copy is the usual reason a fact "isn't found": re-run `scripts/clean_drive_sync.py` before concluding that application_data.md lacks something.
8. The warning `--profile ignored: daemon already running` is normal after the canonical daemon has started. Judge health only by the URL and snapshot produced by the leased command.
9. An LLM run must never inspect or kill browser processes, call `agent-browser close`, remove daemon metadata, remove `Singleton*`, start a temporary profile, or rerun the watchdog. On the first browser transport/session inconsistency, write `retry`, release the lease and stop. Browser recovery belongs only to the deterministic preflight/operator path.
10. The application ledger is append-only. Record attempts only through `hh-apply/scripts/audit_log.py`. Never filter, delete, truncate, rewrite, deduplicate, or repair `application-log.json` inside an LLM run; append a newer correction because latest-per-vacancy semantics already resolve retries and terminal outcomes. Ledger recovery is an operator-only procedure.

## Favorites queue policy: fresh in, stale out
- Selection is newest-first on purpose: an application lands best in the vacancy's first days, so a slot always goes to the freshest Favorite. Never re-order the queue oldest-first.
- The cost of newest-first is that everything behind the head is never reached. Those are expired, not applied to: `hh_expire_stale_favorites.py --apply` (run by the apply preflight right after reconcile) writes a terminal `skipped` row with reason `stale_favorite_expired` for any queued Favorite whose vacancy id is more than 1,000,000 ids behind the newest queued id (roughly 2-4 weeks at the observed 35k-70k ids/day). The next reconcile pass removes it from native Favorites, so the list cannot grow a tail again.
- Reconcile already unfavorites every terminal outcome at the start of the next slot, so a submitted vacancy never costs a second slot being re-opened for confirmation.
- Archived vacancies are terminal on their own: a Favorites card reading "Вакансия в архиве" / "The vacancy is archived" classifies as `terminal_archived` before any ledger branch (true whether or not we applied), gets its like removed, and never takes an apply slot. Detection is the card text on `favorites?tab=vacancies` — the public `api.hh.ru/vacancies/<id>` route is not usable from this host (blocked without a registered app UA).
- Removal happens at list level: `unfavorite_in_list()` clicks the card's own `vacancy-search-mark-favorite_true` star with a pointer sequence, one navigation per results page instead of one per vacancy (133 cards previously meant 133 page loads, each a fresh captcha chance). Verified round-trip on 2026-11-22: the click flips the mark to `_false`, the card stays in the DOM, a second click restores `_true` and the favorites count is unchanged. Any id the list did not clear falls back to the old vacancy-page star, so a failed list click costs time but never correctness.
- Lease owner is not a free-form label: `hh_browser_lease.py` validates the state file's owner (`apply` for `.chrome-hh-apply`, `discovery` for discovery), so a standalone run that acquires as anything else dies with `HH_BROWSER_LEASE_NOT_OWNED` on every browser call. `hh_reconcile_favorites.py` derives the owner from its own profile path.
- Discovery never pauses for backlog. `hh_backlog_gate.py --mode discovery` still runs first in `hh_discovery_preflight_fastcheck.sh`, but only prints its verdict for observability — an `exit 3` there is gone (owner's rule, 2026-11-24). Search must always scan and queue; a full or stale Favorites inventory is the apply path's failure to fix, and throttling search on it hides that failure and starves the queue. The only legitimate skip left is `status=10` (every result on the scanned page already seen).
- Retry cooldowns escalate (6h at 2 attempts, 24h at 3, 72h at 4+) so a captcha-gated vacancy cannot eat a slot every half hour.

### Captcha: pause the session, never retry the submit
- Measured 2026-11-13..21 over 561 ledgers rows: captcha is not a property of a vacancy (20+ vacancies were captcha'd and later submitted fine, up to 4 captchas in a row on unrelated ids) and not a function of pace (11% at gaps ≤35 min, 4% at 35-120 min, 10% above 2 h). What predicts it is the previous captcha: 5% after a clean outcome, 48% after one, 61% after two. A doubtful submit poisons the session window, so retrying inside that window only spends slots and keeps the streak alive.
- `scripts/hh_captcha_gate.py` therefore runs in the apply preflight before the watchdog and before any browser work: 1 consecutive captcha = 90 min of silence, 2 = 240 min, 3+ = 720 min (hard cap); any non-captcha outcome resets the streak. On cooldown it prints `CAPTCHA_QUIET ... wakeAgent:false` and exits 0, so no browser, no model turn and no lease are spent.
- When the cooldown expires while the streak is still open the gate answers `ROTATE_SESSION`; the preflight then closes the Chromium session once (`agent-browser close`) and lets the next command relaunch it. A fresh session is what ended the 2026-11-21 captcha window at ~13:00 (6 of 7 submits clean afterwards).
- Never solve, refresh away or click through a captcha, and never re-open a captcha'd vacancy inside the window.

## Browser fingerprint: launches are not plain headless
- `scripts/agent-browser-wrapper.sh` is the only launch path; `/usr/local/bin/agent-browser` points at it (the watchdog re-installs it as a byte copy on every run, so that file is not where edits belong — edit the script in the profile). A stale copy silently disabled hardening on 2026-11-21, so verify the hardening block is present in whatever is installed before trusting a run. The wrapper exports `TZ=Europe/Moscow`, `AGENT_BROWSER_USER_AGENT` (major version derived from the installed Chrome build), `AGENT_BROWSER_ARGS=--disable-blink-features=AutomationControlled,--window-size=1440,900,--accept-lang=ru-RU` and `AGENT_BROWSER_INIT_SCRIPTS=scripts/hh_stealth_init.js`.
- Never export those variables by hand for one run and never call `/usr/bin/agent-browser` directly: a single launch without them restores the headless / en-US / UTC / `navigator.webdriver` fingerprint, which is the strongest possible mismatch against a Moscow-based resume.
- `AGENT_BROWSER_ARGS` is comma-separated; a space-separated value is ignored without an error (verified). Chrome's own `--window-size` value may itself contain a comma and survives the split.
- Verified 2026-11-21 against httpbin.org/headers, hh.ru and a JS probe: UA `...Chrome/<major>.0.0.0 Safari/537.36`, `Accept-Language: ru-RU,ru;q=0.9`, `navigator.language ru-RU`, `navigator.languages [ru-RU,ru,en-US,en]`, `navigator.webdriver` undefined, TZ `Europe/Moscow`, screen and outer window 1440x900, no captcha modal on `/applicant/vacancy_response`.
- Headless Chrome hardcodes an 800x600 virtual screen whatever `--window-size` says, so the init script corrects `screen.width/height/avail*` to match the 1440x900 window.
- IP is not a country problem: Candidate logged into hh.ru for a year from Montenegro, on a residential connection, and never saw a captcha. So a Moscow resume opened from abroad is not itself a signal, and buying a Russian residential proxy is not justified. What is left on the network side is the datacenter/hosting ASN (the host exits through a Bulgarian hosting range), not the geography — and it is untested, so measure the captcha rate on the hardened fingerprint first and only then consider a residential proxy of any country.

## Login: HH has two steps, and the second one has its own markup
- Step 1 asks for the identifier (email/phone input). Step 2 shows `heading "Введите пароль"` plus a bullet password field and `button "Войти по коду"` — there is **no** email input and **no** "Войти с паролем" switcher.
- A login flow that assumes step 1 always exists aborts at step 2 (`HH_LOGIN_IDENTIFIER_UNAVAILABLE` / `HH_PASSWORD_ROUTE_UNAVAILABLE`) and surfaces as `HH_AUTH_STATE_UNKNOWN`, which looks exactly like an expired session. Symptom: the password in `.env` is never even attempted.
- Rule: `is_login_page` must match `heading "(Введите пароль|Enter your password)"` and `button "Войти по коду"`; when that heading is present, skip the identifier fill and the password-route click and go straight to filling the password field.
- `HH_LOGIN_RESTORED` in watchdog stdout is the only proof that the `.env` password is accepted. After any password change, run the watchdog once manually and require that line before trusting scheduled apply slots.
- Keep auth evidence: on every auth-failure exit the watchdog copies the a11y snapshot and URL into `state/hh_auth_evidence/<stamp>_<reason>.snapshot.txt|.url` (10 newest). Never put a snapshot only in `mktemp` — the trap deletes it and the failure becomes undiagnosable.

## Leaving chats where the employer rejected (отказы)
- No separate skill owns this: the mechanism is cron `224d635a55e9` («HH переписки — вопросы и выход из отказов», `0 8,12,16,20 * * *`) running `scripts/hh_chats_preflight.py` before the model turn, plus `scripts/hh_chat_find.py` / `scripts/hh_chat_send.py` for one-off chat work.
- Leave rule: `DISCARD` / `discard_by_employer`, **or** the vacancy is in the archive (`hh.ru/vacancy/{id}` contains `vacancy-archive-description`); always inside the 14-day activity window and never re-leaving ids recorded in `state/hh_chats_state.json` (`reason` = `discard` | `vacancy_archived`).
- Vacancy state comes from `chat_data.resources.VACANCY`, cached 12h in `state/hh_vacancy_archive.json`; `HH_VACANCY_TTL_HOURS` overrides. `HH_CHATS_DRY_RUN=1` prints `HH_DRY_LEAVE ... why=...` and closes nothing — use it after every rule change.
- UI path: header menu `[data-qa=chatik-chat-menu]` → пункт выхода. Since 2026-11-24 the chatik UI leaves immediately on that click and shows **no** confirmation button, so a missing `chatik-leave-chat-confirm-button` is not a failure: `ui_leave` then re-reads the thread and accepts success when `left=true` (`left_without_confirm`). Never record a leave on a click alone.
- Cheap verification of a batch: `chat_data` for a chat you are still in returns `chat.operations.allowed` with 2+ entries and a full `display`; for a chat you have left the same call returns a stripped `{"chat":{"id":…,"type":"NEGOTIA"}}` with `allowed: []`. Absence from one page of the chat list proves nothing (the list is ~100 of 1500+).
- 2026-11-24: 5 archived chats closed this way (Nexpanse ×2, TANGEM, EastTechConnect, PARTA) and confirmed stripped on re-read.
- Never widen this to "leave every old chat": the owner's standing rule is keep the window at two weeks and leave only rejections.
- A chat whose employer message is only a form request stops being reported once that form's queue row is `cancelled` or `done`: `hh_chats_preflight.py` marks the chat `reported` and prints `HH_CHAT_FORM_SETTLED chat=… status=…`. Without that guard a form Candidate deliberately declined came back every `REMIND_HOURS` for days (Wildberries/Ozon chat 5815541051, cancelled 30.11, still nagging on 03.12). The human path back is `hh_forms_queue.py reopen --url U`.

## Never resurrect a settled form or a closed chat
- Before putting an employer form on anything the owner sees (inbox ask, digest line, card), read its queue row: `hh_forms_queue.py list`. A row already `cancelled` or `done` is settled — asking again about it is a regression, not a reminder. The 02.12 Wildberries/Ozon form (chat 5815541051) was cancelled 30.11 and still surfaced as a fresh question on 08.12 because an inbox ask was written by hand without that check.
- Closing a negotiation the owner declines: `hh_chat_leave_one.py <chat_id>` (chats lease, real UI, records `state["left"]`), and in the same pass withdraw the corresponding inbox item — otherwise the closed thread keeps coming back as a question.

## After filling an employer questionnaire, report it in the chat
- Standing rule, corrected by Candidate 2026-11-26: the chat message is ONE short line, verbatim «Заполнил анкету. Когда ждать следующий шаг?». Never list the fields, blocks, counts, role or gaps — the employer already sees the submitted form, a recap only looks machine-made. Earlier guidance («what I filled in» with bullets) is dead; `scripts/hh_form_chat_confirm.py` composes exactly this line.
- Send with `scripts/hh_chat_send.py <chat_id> <textfile>`: `fill textarea[data-qa=text-input]` then `press Enter`; HH sends on Enter. Verify with the thread API — the last message must be mine and the composer empty; a successful click is not proof.
- Find the right chat with `scripts/hh_chat_find.py find <company>` (matches `display` title/company across the 45-day window); one employer can hold several chats, one per vacancy.

## Employer questionnaires on Google Forms (анкеты)
- Owner of this flow is the skill `hh-forms` (runner, order, bank, policy, pitfalls). This section keeps only the browser-specific notes.
- Fill via a prefill URL, not by clicking the widgets: build `viewform?usp=pp_url&entry.<id>=<value>` (checkbox groups repeat the same `entry.<id>`; the "Другое" option needs `entry.<id>=__other_option__` plus `entry.<id>.other_option_response=<text>`). Parse `FB_PUBLIC_LOAD_DATA_` from the live page for entry ids and exact choice texts — a radio value that does not match the choice text character for character stays unselected.
- Launch Chrome on a profile outside the HH lease list (e.g. `/root/.chrome-forms`); the wrapper enforces `HH_BROWSER_LEASE_NOT_OWNED` on HH profiles, and a form needs no HH session.
- Browser Use cloud sessions cannot toggle Google Forms radios/checkboxes: every option div stays `aria-checked=false` after real CDP and pointer clicks, so JS `click()` "succeeds" without selecting anything. Use the local profile.
- Numeric currency fields accept one number with no explanation: `4258 (от {{SALARY_FLOOR_RUB}})` is rejected as invalid and submit silently returns to the page, so convert the RUB fork at the CBR rate and enter the bare number.
- Verify the send by the confirmation text ("Спасибо! Мы изучим анкету и вернёмся к вам."), not by the click returning.
- Preferred local runner: `scripts/hh_form_fill.py` (v2, 2026-11-23). Order matters: choose the role FIRST (it re-renders the section and wipes inputs), then fill identity by question title ("имя", "telegram", "резюме"/"hh.ru", "linkedin"), then the answers bank `state/forms/answers.json` (rules: match keywords → text|choice value), then `--sections N` to walk forward. Every text value is read back and compared (`verify_mismatch`), and `--submit` refuses while any required question is unanswered, returning exit 3 with a MISSING list.
- Address form inputs by your own attribute (`el.setAttribute("data-hh-f", i)` on each listitem's input, then `fill '[data-hh-f="3"]'`): `div[role="listitem"]:nth-of-type(n)` does NOT match listitem order on Google Forms and silently writes the value into the wrong field.
- Read `candidate:` keys with the real 2-space indent and stop at `positioning:`; a `\s{4}` regex matches nothing and the form goes out with an empty name.
- Form runs need a lease owned by `chats`: the lease helper aliases every legacy state path to `/tmp/hermes-hh-browser-lease.json` and expects `owner=chats` there. Acquire via `bash scripts/hh_lease_chats.sh acquire chats`, or the wrapper answers `HH_BROWSER_LEASE_NOT_OWNED` even though `status` shows an active lease under another owner.

- Policy, set by Candidate 2026-11-23 and stored as `"policy": "ask"` in `state/forms/answers.json`: when a required question has no data, do NOT submit and never substitute "нет данных" to get past it — collect the questions and send them to him, then fill the form after his answer. Unanswered required fields must also never be dropped silently at the end of a section.

## Invitations to continue the dialogue — signal at once (standing rule)
- Standing rule, set by Candidate 2026-11-25: when a recruiter moves the conversation off the chat page or asks for a live step — a messenger contact (`t.me`, `wa.me`, `@handle`), a phone number, a call-booking link (calendly, cal.com, meet, zoom, teams), an interview invite in words («приглашаем», «созвон», «собеседование», «продолжим в…») or a questionnaire link — he must be told **immediately**, with the context: vacancy, company, exact quote, every link, the handle/phone, and the chat URL.
- Mechanic: cron `9668b2bb738c` («HH приглашения — сигнал о продолжении диалога», `*/15 7-22 * * *`, no-agent) runs `scripts/hh_invite_watch.py`; it now appends each fresh invitation to `state/needs_you/invites.jsonl` (delivery to the owner) in addition to its Matrix report. An empty run prints nothing. Read-only by design: chat list → invitation match → one `chat_data` call per fresh invite. Per-message dedupe lives in `state/hh_invites_state.json` (`seen[chat_id] = last message id`), so an invitation is signalled once, not every 15 minutes.
- Never fold an invitation into the 4-hourly digest and never let the `reported` throttle swallow it: the owner's words are «сигнализируй мне и присылай контекст со ссылками. Сразу же».
- Auto-ack boilerplate («резюме на рассмотрении») is not an invitation, even when it contains the word «приглашаем» — the watcher short-circuits on `ACK_WORDS` before matching.
- Forgetting to check for this while replying manually is the failure mode: before drafting any chat answer, run `python3 scripts/hh_invite_watch.py` once (or read `state/hh_invites_report.txt`) to see whether an invitation is already waiting.

## «Стол»: handmade asks from asks_to_inbox.py must be re-checked, not trusted
- `scripts/asks_to_inbox.py` writes three hand-made inbox asks about live chats and carries no chat link (chat=`api_…` session), so the queue can neither dedupe nor verify them. One of them (P8 «Работодатель 2 декабря прислал Google-форму… не хватило фактов») turned out to be the Wildberries/Ozon form `forms.gle/rzsXDvCaognQgeDr6`, cancelled by Candidate on 30.11 — a pure regression.
- Before sending such an ask: grep its wording in `state/forms/queue.jsonl` / `state/forms/chat_plans/`, and if the row is `cancelled`/`done`, withdraw it (`Store.proposals_withdraw([id])`) plus a `settled` note in `state/hh_pending_asks.json` instead of a card.
- Also make `state/needs_you/ask_links.json` claim the case for the open ask (`{"P9": {"chat": …, "urls": [form url]}}`) — otherwise the same employer arrives twice, as `form:<url>` and as `ask:Pn`.

## Delivery rule: a file or a Matrix line is not telling Candidate
Set by Candidate 2026-12-10 after he learned about a lost invitation and about two questions stalled on missing facts: **anything that waits on him must reach his phone, not a log.** The mechanism is called **«Стол»** (code: `scripts/needs_you.py`, state: `state/needs_you/`, job: `d66d783f4a77` «Стол: что ждёт кандидата»). One table for all of it.

- Queue (the «Стол»): `scripts/needs_you.py` over `state/needs_you/`. Sources: `invites.jsonl` (appended by `hh_invite_watch.py`), `questions` in `state/hh_chats_report_latest.json`, pending rows of `state/forms/queue.jsonl`, open `proposals`, and `blocked.jsonl` (things the assistant itself flagged).
- После ответа в чате (моего или его самого) ставить чат в `state/hh_chats_state.json` → `handled[<chat_id>]`: `needs_you.collect()` пропускает такие чаты и пункт не возвращается в «Стол».
- Карточка живёт в содержимом строки `messages` (`role=tool`, `tool_name=hermes_card`); сжатие контекста заменяет это содержимое заглушкой «demoted» — и `card_need()` перестаёт её видеть, Инбокс пустеет при живых вопросах. Лечится перевыпуском карточки, а не правкой `inbox.json`.
- Закрыть карточку без ответа тоже можно вручную: в `app-bridge/inbox.json` → `closed` добавляется `<profile>:<session>:<card_id>`, где `card_id` — число из `session_counts(...)`, а не id строки `messages`.
- `scripts/asks_to_inbox.py` заводит вопросы в инбокс и дедуплицирует по **всей** истории (`store.proposals(limit=300)`), а не по открытым: иначе отвеченный вопрос возвращается новым id на следующем прогоне (P3/P5 → P7/P9, 2026-12-11). Закрытые случаи снимать `Store.proposals_withdraw([id])` — `work_propose` отвечает `not_the_user` на вопрос из чужого чата.
- Перед тем как отвечать на «работодатель задал вопросы», читать чат (`scripts/zz_read_chat.py <chat>`): у вопроса 25.11 было 3 пункта, а не 8, и ответ ушёл ещё 29.11 — карточка врала, потому что текст был вбит руками.
- Cron `d66d783f4a77` («Стол: что ждёт кандидата», `*/30 7-23 * * *`, agent, script `needs_you_propose.sh`, deliver `bot-chat:orchestrator`) заводит каждый новый пункт **вопросом** (`scripts/needs_you.py propose` → `work_store.proposal_add` с вариантами): такой пункт висит в списке «Needs you» в Conduit до ответа и приносит ответ в Bot Chat. Пуш больше не дублируется: Conduit сам уведомляет о вопросах. `NEEDS_YOU none` → ответ «пусто».
- `propose` решает и судьбу пункта: если заведённый вопрос ответили или сняли, ключ уходит в `state/needs_you/sent.jsonl` и больше не предлагается; пока вопрос открыт, повторного вопроса нет (`state/needs_you/proposed.json`).
- A card must be sent from **the chat Candidate reads**. The app's Инбокс counts only `hermes_card` rows in a chat it lists (`app-bridge/inbox.json`), and a cron run writes into its own hidden session — those cards exist but never show up. Verified 2026-12-11: `session_counts()` returned `needs=[]` for a card sent by the cron run, and 2 needs once the same questions were sent from the api chat.
- So: on any turn in his chat, before replying, run `python3 scripts/needs_you.py notify`; every `NOTIFY` line still unshown becomes one card (max 2–3), then `python3 scripts/needs_you.py ack <key> ...` for exactly those keys. `ack` without keys marks everything and is wrong when a card was skipped.
- A card whose payload never reached the tool is invisible: rows of 327 chars are schema errors (`use option actions or buttons on a card, not both`, `action needs a message`), and `card_need()` cannot parse them, so Инбокс stays empty while the answer says «доставлено». Check the tool result for `"shown": true`, not the intent.
- Stopping because a fact is missing is a delivery event, not a quiet wait: `python3 scripts/needs_you.py block --title "<what is blocked>" --url <link> --why "<which fact is missing>"`. Then continue with something else. Never park an answer in `ask_queue.jsonl` and call it handled.
- Dedupe: `state/needs_you/sent.jsonl` by `key` (`invite:chat:at`, `question:chat:last_time`, `form:url`, `ask:id`, `block:<hash>`). One case must arrive once, not as question + form + ask — `state/needs_you/ask_links.json` maps an open ask to the chat (`chat`) and links (`urls`) it already covers.
- Never propose a proposal: `collect()` also emits kind `ask` for every open proposal, so `propose`/`notify` must filter `item["kind"] != "ask"`. Without that filter each run re-asks its own previous question and one form produces an endless chain (2026-12-14: P11 → P12 → P13 every 30 min, all the same FELFRI questionnaire).
- Card pitfall: a card cannot carry `style: option` actions and url buttons at once — the tool answers `use option actions or buttons on a card, not both`. For invite/question/form put the link inside the option's `message` and use options only.
- Do not create a second channel of the same kind: no separate "questions" digest, no per-producer alerts. Producers write facts, the queue delivers.

## Invariants
- Never store credentials in a skill, prompt, memory, log, or /tmp.
- Never use CDP, Browserbase, browser_exec, --session-name, or JSON browser state.
- Discovery and Favorites apply must run sequentially: one shared complete-run lease protects the browser across both workflows. A busy preflight defers without waking the model.
- `application-log.json` history must never shrink during a cron run.
- hh-apply remains the sole authority for CV choice, cover letter, form answers, verification, and submission.
