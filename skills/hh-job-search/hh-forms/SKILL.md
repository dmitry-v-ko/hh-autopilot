---
name: hh-forms
description: Fill employer questionnaires (Google Forms) and report them.
---

# Employer questionnaires (анкеты)

Owns every questionnaire an employer sends after a response: Google Forms, Яндекс Формы, embedded forms. `hh-runtime` stays the browser/login authority; this skill owns the questionnaire flow itself.

## When to Use

- An employer replied with a link to an outside form (Google Forms / Яндекс Формы) in an HH chat.
- An HH response form hands off to an external questionnaire after the application.
- Candidate sends a form URL and asks to fill it.
- A form came back half-filled, stopped at `HH_FORM_NOT_READY`, or refused to submit.

## Entry points

- A chat digest finds a form link in an employer message → treat it as stage `questionnaire` for that vacancy, never as a block or retry.
- An application form itself links to an outside questionnaire → same handoff, same runner.
- Manual run by Candidate with a URL.

## Runner

```
bash scripts/hh_lease_chats.sh acquire chats --ttl 900 --max-commands 120
python3 scripts/hh_form_fill.py --url <form-url> --role "<role from vacancy title>" --sections 3 --out state/forms/<slug>.json
bash scripts/hh_lease_chats.sh release <token>
```

`--submit` sends; `--dump-only` only reads the form; `--force` overrides the submitted-journal guard. Exit 3 means required questions have no answer — that is the normal stopping point, not an error. Exit 6 means the form itself demands a Google sign-in (see below). The exit code is now written into the text answer log (`Код выхода: N`), so a run that stopped for missing answers is never confused with one that could not work the page.

Page count is never passed by hand: `--sections 0` (the default) walks forward while a "Далее" button exists and stops on the page that already carries "Отправить". Guessing the number is what used to leave a run stranded on the last page. Each page writes `state/forms/<slug>.progress.json`, so a run cut off mid-form logs `HH_FORM resume from page=N` next time and the gap is visible instead of silent; the file is deleted on a confirmed submission.

**Google sign-in wall.** Some forms open and fill anonymously but refuse the response: submit redirects to `accounts.google.com` and the URL becomes `…/formResponse`. The runner reads the page after the click, sets `blocked_reason=login_required`, marks the queue row `login_required` (exit 6) and stops — it does not "repair" fields, because the answers on the page are correct and the wall is on Google's side. Only Candidate can clear it by signing in once in the HH browser profile; until then such a vacancy is reported, not retried.

Retry is blocked in three places, because one was not enough: `login_required` is a final queue status (`hh_forms_queue.add()` no longer resurrects it as `pending` with `tries=0`, `next_item()` never picks it), `hh_form_fill.py` returns exit 6 with `HH_FORM LOGIN_WALL_PENDING` before it opens the browser, and the human path back is `hh_forms_queue.py reopen --url U` after the sign-in. Without all three the same wall was played five times over three days, once per 12-hour chat digests.

## Hard order

1. Wait for `div[role="listitem"]` (25 × 1.5 s). If it never appears, report `HH_FORM_NOT_READY` with the URL and title instead of pressing on.
2. Choose the role FIRST — it re-renders the section and wipes everything typed before it.
3. Fill the identity block by question title, not by position: "имя/фамили" → name, "telegram/телеграм" → handle, "резюме/hh.ru" → resume URL, "linkedin" → profile. Source: the `candidate:` block of `skills/hh-job-search/config.yaml` — keys sit at 2-space indent and the block ends at `positioning:`.
4. Then the answers bank `state/forms/answers.json`; then advance section by section, collecting `missing`.

## Values that actually stick

- Address inputs by your own attribute: tag each listitem's input with `data-hh-f=<index>`, then `fill '[data-hh-f="3"]'`. `div[role="listitem"]:nth-of-type(n)` does NOT follow listitem order and writes the value into a neighbouring field.
- Setting `.value` from JS is reverted by Google Forms. Use the browser's real `fill`, then read the value back and compare (`verify_mismatch` must stay 0).
- A radio click needs pointerdown, pointerup and click at the element centre; a single click can report success without selecting.

## Where the answers come from

Five sources, in this order of precedence. Nothing outside them ever becomes an answer. When SSOT `facts.json` and the Drive context disagree, update both in the same pass: no stale copy is left anywhere, and no line is kept 'marked as outdated'.

1. **Candidate card — `skills/hh-job-search/config.yaml`, block `candidate:`** (2-space indent, ends at `positioning:`). Holds name, phone, email, telegram, linkedin, preferred_contact. Feeds only the identity block of section 1, matched by question wording, never by position.
2. **Where we stopped — `state/forms/RESUME.md`.** Read it first in a fresh thread: which role, which form URL, what is filled, which fields are waiting, what not to touch. Regenerate it whenever a form dump is written.
3. **Knowledge topics — `state/forms/knowledge.json`.** Each topic names the facts it is allowed to use in `fact_refs`, and those ids resolve in the SSOT `/data/.hermes/shared/profile/facts.json`; the topic itself holds only intent, bounds and voice samples. Facts are never copied into a topic — a local `facts` entry is a leftover to be migrated, not a source. `state/forms/answers.json` is the older rule list (`match` keywords → value) and is only consulted first for rules already written there.
4. **Drive context — SSOT for CV, cases, advantages, cover letters.** Canonical path `/data/.hermes/shared/profile/cv/` (same files every profile reads; `/tmp/cv_share` is only a per-run cache, refresh with `clean_drive_sync.py`). What lives where:
   | Question is about | File |
   |---|---|
   | Salary expectation, timezone, networking, cover letter tone | `context/application_data.md` |
   | Measurable cases: what was done, before/after metrics | `context/cases.yaml`, `context/cases_readable.html` |
   | Positioning for an AI / CMO role, strengths and claims | `context/advantages_AI.md`, `context/advantages_CMO.md` |
   | Long narrative, career history, projects in detail | `context/candidate_combined_context.md`, `context/summary.md` |
   | Which CV belongs to which role, its wording | `cv_profiles.yaml`, `cv_actual/cv_*.md` |
5. **The form itself** — question titles, exact option strings, hints. An option is chosen only when its text matches character for character.

How the work splits: the runner fills sources 1 and 2 automatically. Source 4 is read by the agent when composing an answer that the topic's facts do not yet cover, and what the agent writes lands as a `style_sample` plus a new alias of that topic — so the next form asking the same thing needs no composing at all. Source 5 is what the runner reads live on every run.

Rules that hold regardless of source:
- Numbers — MRR, ad budgets, win rate, cost per winner, CAC, conversion percentages — are used only if that exact number is written in one of these files or said by Candidate. Never derived, averaged, rounded up or reconstructed from a story.
- No source, no answer: the question goes into the MISSING list and is sent to Candidate (see Policy: ask). "Нет данных в профиле" is a report to him, never text typed into the form.
- Nothing comes from the KB, from other domains, from other people's vacancies or from earlier letters written for a different role.
- A source that contradicts another is resolved by Candidate, not by averaging: send both versions and ask.

## How answers are written: fresh each time, inside evidence

A topic is not a canned text. It is **facts + bounds**, and every answer is composed for the question actually asked.

```
topic = { id, title, intent, aliases[],
          facts[{id, text, numbers{}, source, as_of}],
          bounds{max_words, min_words, forbidden[]},
          style_samples[{question, text, at}]   # ≤5, examples of voice, not templates
          answers{choice{}, short, long}        # cache for near-identical wording only }
```

Before writing, pull the pack: `python3 scripts/hh_forms_kb.py compose --question "<текст вопроса>"` → topic, facts, bounds, allowed numbers, last samples, format.

What is allowed when composing:
- reframe the same facts for the exact question asked, choose which facts to lead with, drop the ones the question does not ask about;
- change length to fit the field (one line vs paragraph), change register for the role, write in the language of the form;
- merge facts from one topic only — the topic is the scope, and the question decides the emphasis.
- take the voice from `style_samples`, never copy a sample verbatim when the question differs.

What is forbidden:
- any fact, number, metric, date or tool that is not in that topic's `facts` (this is what makes improvisation safe);
- rounding up, converting percentages, inventing a period or a market;
- exceeding `bounds.max_words` or using a phrase from `bounds.forbidden` (e.g. claiming team results as personal).

Guard before anything goes into the form — `python3 scripts/hh_forms_kb.py check --topic <id> --text "<готовый ответ>"`: exit 0 only if every number in the text exists in the facts and the bounds hold; otherwise exit 5 with the offending numbers. `save --topic <id> --question "..." --text "..."` runs the same guard, so a text with invented numbers never enters the base.

Cache rule: a stored answer is reused only when the new question matches a sample's wording at ≥0.75 similarity. Below that the runner prints `HH_FORM COMPOSE_NEEDED topic=… question=…` and the answer is written fresh from the facts — this is the improvisation you are allowed, and it keeps paraphrased questions from producing duplicates.

Saving the same text under several wordings is the normal case, and `save` must keep every one: a duplicate is the same **question** (≥0.95), never the same **text**. Deduping by text left each topic with one single wording, so a ready answer scored 0.38 against the form's own phrasing and the field went to Candidate anyway.

## How answers accumulate: topics, not question-answer pairs

Knowledge lives in `state/forms/knowledge.json` (version 4) and is served by `scripts/hh_forms_kb.py`. Unit of memory is a **topic** — one stable intent, not one wording.

```
topic = { id, title, intent, aliases[], answers{choice{}, short, long}, source, as_of }
```

Rules that keep the base from bloating:
- **One topic, many wordings.** A new phrasing of a known question adds an alias, never a second answer. `title` is the canonical wording, `aliases` are paraphrases actually seen.
- **Matching is by meaning, not keywords.** `hh_forms_kb.match()` scores every title/alias with 0.6·character-trigram Dice + 0.4·stemmed-word Dice; ≥0.40 is a hit, 0.26–0.40 is a proposal, below that a gap. Paraphrases and reordered words survive; the `match` list in `answers.json` is only a legacy path kept for already-written rules.
- **Duplicate aliases are merged at ≥0.85** similarity — visible in `hh_forms_kb.py report`, which also lists topics still without an answer.
- **Topic cap is 15.** A question that fits nothing is not a new topic by default: it becomes a gap in `state/forms/questions_log.jsonl`, and a new topic is created only after Candidate agrees. This is what stops two near-identical topics from appearing.
- **Answers are stored per format, not per question:** `answers.choice` maps the topic's own key to the form's option text (option matching tolerates longer form variants, e.g. `Utilities (VPN, privacy, productivity)` ← `Utilities`), `short` for one-line inputs, `long` for paragraphs — and only as a cache for near-identical wording. The facts do the work; the cache only saves tokens.
- **Every number carries `source` and `as_of`.** A new value for the same metric updates the existing statement and bumps `as_of`; it never becomes a second number.

Loop for one form run:
1. `hh_form_fill.py` fills identity from `candidate:` and answers from the old bank, then from topics.
2. A question with no answer is logged as `hit` (topic known, answer missing) or `propose`/`none` (wording or intent not recognised).
3. Candidate's answer is captured as `facts` of that topic (with `source` and `as_of`); the wording he liked is saved with `save` as a `style_sample`, and a new question wording is appended to `aliases` in the same step.
4. Weekly: `python3 scripts/hh_forms_kb.py report` (coverage, near-duplicate aliases) and `learn <dump>.json` on fresh dumps (proposals and gaps, identity and role labels skipped by design). This runs itself every Monday 10:00 as the cron job "Анкеты — недельный обзор базы знаний" (`scripts/hh_forms_kb_review.sh`, delivery to the HH Matrix room) — read its output, promote aliases above 0.85, merge topics that report as duplicates, and put gaps to Candidate as one question, not one per form.

Never: a topic per vacancy, an invented number to close a gap, or a second answer because a question was reworded.
## HH chats: the same bank answers the dialogue, not just the form

A question an employer types into an HH chat goes through the same knowledge and the same number guard as a form field. The adapter is `scripts/hh_chat_answer.py`; there is no second set of facts.

```
python3 scripts/hh_chat_answer.py plan --chat <chat_id>          # Q1..Qn + status + topic
python3 scripts/hh_chat_answer.py compose --chat <id> --answers <file.json>
python3 scripts/hh_chat_answer.py send --chat <id> --answers <file.json>
python3 scripts/hh_chat_answer.py ask --short                    # what really waits for Candidate
```

- `plan` splits the employer's message into numbered questions (`NUM_RE` only accepts a 1..K sequence; the greeting is cut first; several questions in one paragraph are split on `?`) and matches each against a topic. Status `ready|compose|weak` means the bank has facts; `ask` means it does not. Plans land in `state/forms/chat_plans/<chat>.json`, unresolved items in `state/forms/ask_queue.jsonl` (deduped by `KB.norm`).
- Answer file: `{"answers":[{"n":1,"topic":"...","text":"..."}]}`. The text is written fresh from that topic's facts, in Russian, no new numbers.
- `compose` refuses on two things only: a number that exists in no SSOT fact (any fact, not just this topic's — a correct metric from a neighbouring topic is not a lie), and a `ready|compose|weak` question left unanswered. `ask` questions never count as misses; they are listed in a `CHAT_PARTIAL ask=…` line. Numbering is applied only when replies are contiguous from Q1, otherwise plain paragraphs — a wrong number in front of an answer is worse than none.
- Send only when `CHAT_COMPOSE ok` came without `CHAT_PARTIAL`. With `CHAT_PARTIAL`, the prepared text stays in `state/forms/chat_plans/<chat>.out.txt` and the open questions go to Candidate.
- `ask --short` re-checks every queued question against the bank and drops the ones that are covered now (`covered_by_bank=`), so a topic added later closes old asks automatically.
- The chat preflight cron (`224d635a55e9`) calls exactly this sequence; a question never becomes an improvised free-text reply.

## Answers bank format

`state/forms/answers.json` → `{ "policy": "ask", "rules": [{ "match": ["ниши"], "type": "choice|text", "value": "..." }] }`. `match` keywords must all appear in the question title (lowercase). Only facts from Candidate's profile and cases go in; numbers (MRR, budgets, win rate, CAC) enter the bank only in his own words.

## Policy: ask

Candidate's standing choice: on a required question with no data, the form waits. Never invent an answer, never write "нет данных" to get past a required field, never submit a half-filled form. Send him the MISSING questions verbatim, add his answer to the bank as a rule, re-run with `--submit`.

## Submit and confirm

- Submit only with an empty required-`missing` list; confirm by the "Спасибо, мы изучим анкету" page, never by the click returning.
- Each submission appends `{at, url, role, fields}` to `state/forms/submissions.jsonl`; the runner refuses to redo a URL already there (`HH_FORM_ALREADY_SUBMITTED`) unless `--force`.
- Then post exactly one short line into that employer's HH chat — «Заполнил анкету. Когда ждать следующий шаг?» — with `scripts/hh_chat_send.py <chat_id> <textfile>` and verify via the thread API (last message mine, composer empty) — see `hh-runtime`. No field lists, no counts, no recap of what was answered.

## Pitfalls seen in production

- Loop guard: if the employer's auto-questionnaire returns the identical question within seconds after each of two consecutive chat answers (seen 2026-12-17, Staffberry chat 5873596264: three identical questions, three identical answers), the bot is not registering chat replies. Do not send a third and fourth copy — report the loop to Candidate and let a human check the questionnaire widget on hh.ru.
- Lease owner must be `chats`: the helper aliases every legacy state path to `/tmp/hermes-hh-browser-lease.json` and the wrapper rejects other owners with `HH_BROWSER_LEASE_NOT_OWNED` while `status` still shows an active lease. Use `scripts/hh_lease_chats.sh`.
- `title=None` in `HH_FORM_NOT_READY` usually means the page never opened (lease refused or dead tab), not a slow render — check the lease before retuning the wait.
- Never leave a lease held after a failed run; the chat preflight cron then fails until it expires.
- One form can branch by role: the role question re-renders sections, and each role carries a different question set (Growth Manager and Creative Strategist on the same URL ask different things). Always pass the role from the vacancy title; never reuse a dump made for another role.
- Live `send` is never a test bed: a smoke run with fact-dump answers reached a real employer chat (STARTEAM, 2026-11-25). Verify a new guard on `compose` output and `CHAT_SEND_REFUSED`, never by letting `send` run against a live chat id.
- `send` refuses with exit 6 (`CHAT_SEND_REFUSED partial ask=…`) when any `ask` item is unanswered; `--allow-partial` is the only way past it, and half an answer is worse than a prepared one waiting.
- A field the form marks invalid after a text answer is usually typed wrong, not unanswerable: `Ожидания по доходу в месяц, $` takes a bare number (`4000`), and a sentence with "от … в месяц, точнее — после обсуждения" keeps `aria-invalid` on. Numeric questions get the figure alone; the prose about discussing terms belongs in free-text fields only.
- Validation errors must be read from `[aria-invalid="true"]` alone. `[aria-describedby]` also sits on ordinary hint text, so including it invents errors that are not there and sends the base off repairing correct answers.
- Reading the page once right after `open` can return `fields=0` while `div[role="listitem"]` already reports 8: the question titles render a beat later, and one empty dump ended a whole run as `section=1 fields=0 filled=0`. Retry the dump up to 6 × 2 s before concluding the page is empty.
- The transcript is rendered from `report["sections"]`, which is the dump taken *before* filling — it printed «ответ: — пусто» for a form that had been filled and confirmed. The values that really went out live in `report["sections_state"][…]["filled|chosen"]`; merge them into the snapshot before writing the JSON and the transcript, and count `answered` from `sections_state`, not `len(sections)` (that counted pages and wrote `answered: 1` for 8 answers). `write_transcript` also refuses to overwrite an existing file without `force=True`.
- Таблица (grid/matrix) — одно `div[role=listitem]` с множеством `div[role=radiogroup]` (строка = навык). До 2026-12-01 такой блок читался как один вопрос с 96 вариантами и оставался пустым: форма молча не отправлялась. `hh_form_fill.py` теперь распознаёт таблицу (`rows` в дампе), заполняет построчно через `choose_grid_row()`, уровни берёт из `state/forms/skills_matrix.json` (ключами — нормализованные названия, `_norm()`). Строки без оценки собираются в один `missing` с `rows_missing` — спрашивать одним сообщением, а не 24.
- Правило маршрута: анкета из чата идёт в очередь форм и заполняется раннером (`python3 scripts/hh_form_fill.py --url …`), а не руками в живой сессии. Длинные формы и таблицы съедают запас шагов и обрываются на середине; раннер продолжает с `state/forms/<slug>.progress.json`.
- Заполненные уровни после первой отправки — уже публичный факт для этого работодателя: держать их в `skills_matrix.json`, чтобы следующая форма с тем же набором навыков шла без вопросов.
- Grid questions (one `div[role=radiogroup]` per row) are the silent killer: a 24-row skills matrix filled by matching `aria-label` text leaves most rows empty, and Google then refuses submit with no visible reaction — the click looks dead. Fill by row order (`[...grid.querySelectorAll('div[role=radiogroup]')]` → radio with `data-value` = the level), then assert `checkedRows == total` before touching submit. The only reliable hint appears after a submit attempt: `Выберите вариант ответа в каждой строке.` — so one submit attempt is also a validation probe, not just a send.
- A submit that landed is visible in the URL, not only in the text: `…/formResponse` plus `Ответ записан.` (or the employer's custom receipt). A page still showing `Отправить` after a 3–5 s wait means the click never reached the button, not that the form is slow.
- "Далее" on a section with unanswered required fields silently reloads the same section. The runner compares the question titles of consecutive sections and stops with `next=stalled-same-page` instead of recording the same section twice; the missing list is deduped before reporting. On the stall the runner now re-counts that page's required-but-empty fields (`stuck_required()`) and adds them to `missing`, so the log names the questions that blocked the page instead of ending with a vague "форма снята без сабмита" at exit 4.

## Salary — "рыночная" first, numbers only when there is no free text

Topic `salary_expectation` (facts `expectation.salary.policy` + `expectation.salary.numbers`) enforces this in `answer_for()`:

- free-text field → «Ожидаемая зарплата рыночная. Детали зависят от условий, формата работы, целей и ожиданий от роли — готов обсудить это на следующих этапах.» The word "рыночная" is the user's own answer; the figures never appear here, and "не называю цифры" / "затрудняюсь ответить" are forbidden.
- field that takes no text (`type: number|numeric|integer|currency`, or a title demanding digits only) → `answers["numbers"]`, "от {{SALARY_FLOOR_RUB}} либо от {{SALARY_FLOOR_USD}}".
- radio/choice field → the option whose figures match our floor: "от {{SALARY_FLOOR_RUB}}" beats "{{SALARY_OPTION_LOW}}–{{SALARY_OPTION_HIGH}}"; every option below the floor means `missing`, ask the user.

`reuse_always: true` on the topic lets the same wording answer differently-phrased questions; it is a policy sentence, not a voice sample. When the SSOT fact changes, edit the fact, the topic and the Drive context in one pass — nothing is left behind as "outdated".

## Submission is not done until the form says so

Clicking submit is not a submission. After the click, read the receipt the form itself prints and keep it word for word.

- `scripts/hh_form_fill.py --submit` waits 3 s, then reads the page for the receipt ("Ваш ответ записан", "Спасибо", "your response has been recorded"). The matched lines go into `state/forms/submissions.jsonl` as `confirmation`, next to `at`, `url`, `role`, `submitted`, `answered`.
- No receipt → the runner does not stop and ask: it reads what the page says, repairs and tries again, up to 3 attempts (`submit_with_repair`). Flagged fields are matched to the dumped fields by their question text and refilled from the knowledge base (`answer_for`); a field the base cannot answer is left alone, never guessed.
- Only what the base cannot fix comes back to the user: `HH_FORM SUBMIT_UNCONFIRMED page_said=… flagged=[…]` plus `state/forms/submissions.jsonl` with `repairs`, `submitted: false`, exit code 4. Never say "анкета отправлена" on top of that.
- Escalate with names of the fields the form complained about and the page's own words — that is what the user needs to answer.
- Validation errors ("заполните обязательные поля") are filtered out and never count as a receipt.
- Where the receipt goes depends on context: unattended runs keep it in the log line plus `submissions.jsonl`; an interactive run shows the text to the user as-is; a form attached to a vacancy also gets the receipt in the HH chat message.
- Quote the receipt verbatim. It is the only proof the employer's side has the answers, and it is what the user is owed after every submission.

## Fill loop and score loop — one evaluation, one file

Filling is not one heroic session; it is a queue served by a worker, and one score measured against one intent file.

Fill loop (no-agent cron, every 30m, `scripts/hh_forms_worker.sh`):
- `state/forms/queue.jsonl` holds one row per form (`pending|needs_answers|unconfirmed|blocked|done`, `tries`); add with `python3 scripts/hh_forms_queue.py add --url U --role R`.
- Worker takes exactly one item, waits up to 4 min for the browser lease (6 x 40s), fills with `--submit`, and marks the item by the real exit code: 0 done, 3 needs_answers, 4 unconfirmed, 5 blocked. Never mark `done` without form confirmation.

Review loop — one, not two (weekly cron `34c2e89ee538`):
- Every run leaves a file in `logs/hh-forms/answers/<date>/<run_id>.md`, including blocked runs. That file is the only thing the score reads (`scripts/selfimprove/adapters/hh_forms.py`), so a run without a file is a run the process cannot see.
- `python3 scripts/selfimprove/core.py --skill hh-forms` scores the whole skill against `domains/hh/INTENT-hh-forms.md` and prints per-criterion gaps with evidence: the failing run's file and the reason quoted from it.
- `--to-backlog` writes those gaps into `state/selfimprove/backlog.jsonl` with `source=intent`; the weekly run applies up to two high-priority items, verifies, then `--close <id> --note "what changed"` or `--drop`. Qualitative per-run judgement belongs here too: the same run reads the transcripts when acting on a gap, so a separate critic with its own score and its own review store is not needed — two numbers for one process is the bug, not the feature.
- Retry after a dead run lives in `state/forms/queue.jsonl` (`blocked`, `tries`), not in a second list. A blocked run marks its queue row; the worker picks it up again.

Journal signatures added with this loop: `HH_SESSION start=<run_id>`, `HH_SESSION done=<run_id> exit=N`, `HH_FORM_BLOCKED reason=HH_BROWSER_...` (browser unavailable, exit 5, no `eval` afterwards). `HH_FORM_NOT_READY` now means only "page really not ready" and still carries the page title.

Intent loop (what all of the above is measured against):
- `domains/hh/INTENT-hh-forms.md` is the north star: why the skill exists, what 10/10 looks like, and what counts as a failure. A form sent with invented or wrong data scores 1-2; so does a run that failed and said nothing. Those stop-signals are applied by the score itself, before the weighted sum.
- `python3 scripts/selfimprove/core.py --skill hh-forms` (or its thin wrapper `scripts/hh_intent_score.py`) measures the whole skill against the intent, not one run: delivery (confirmed submissions), accuracy, autonomy (required fields sent back to Candidate), coverage (topics that have facts or answers), honesty (every failure named in its file). Prints `score`, `threshold=8.0`, per-criterion breakdown, and for each failing criterion the file and reason it rests on.
- `--to-backlog` writes those gaps into the shared queue `state/selfimprove/backlog.jsonl` with `source=intent` and the criterion they raise. `--json` for machine reads. Threshold is 8/10, measured after every form.
- Criteria, weights, targets and stop signals live in the YAML head of `domains/hh/INTENT-hh-forms.md` — not in code. `python3 scripts/selfimprove/core.py --skill hh-forms` scores any skill that has an intent file plus an adapter in `scripts/selfimprove/adapters/`; `scripts/hh_intent_score.py` is now a thin wrapper over it. Changing a weight means editing the intent head, not a script. A criterion whose `stop_below` is crossed caps the whole score at `stop_cap` (2 for forms), so good arithmetic never hides a bad outcome.


## Every form leaves a text copy — hard rule, not a flag

After every dump the runner writes a plain-text transcript of the whole form to `logs/hh-forms/answers/<YYYY-MM-DD>/<run_id>.md`: question, its hint, the answer that was given (or "ушло кандидату / вариант не выбран / пусто"), then totals and whether the form confirmed receipt. Written by `scripts/hh_answers_log.py`, called from `hh_form_fill.py` immediately after the JSON dump — there is no switch to turn it off. A run that never reached the page (blocked lease, dead URL) also writes a short file saying why: an attempt without a file is an attempt the process cannot see.

This file is also the only input to the score. `scripts/selfimprove/adapters/hh_forms.py` reads the header lines (`Отправлено`, `Причина`, `База`, `Полей`, `Расхождений при вводе`) and nothing else — no dumps, no knowledge base, no submission logs. So a fact that should affect the score must be a line in the transcript; if the measurement seems wrong, fix the file's header, not the adapter.

- Why: the per-form JSON (`state/forms/<role>.json`) is overwritten on the next run of the same form, and the log is a debug trace. The text file is the only durable answer to "what exactly did this employer receive".
- A run that produced a dump but no transcript counts as incomplete. Check with `python3 scripts/hh_answers_log.py --list`; repair old dumps with `--backfill`.
- A dump written **outside** the runner (live session, manual submit) holds `sections_state` instead of `sections`, and used to render as «Полей: 0, с ответом 0» — a confirmed submission the score then read as a miss (CMO / Head of Growth, sent 01.12.2026, scored as `login_required` for four days). `_counts()` now falls back to `sections_state`, `render()` accepts a string `confirmation` and prints the per-section state, and `--backfill` picks such dumps up (dump time = file mtime). Before declaring a `login_required` form open, grep `state/forms/submissions.jsonl` for its URL: a submission record with a receipt outranks a stale transcript.
- One retention term for the pair: `logs/hh-forms/*.log` and `answers/*.md` both live 120 days (60 under disk pressure, 30 in emergency). `scripts/disk_cleanup.sh` block 1b prunes both, and the global 7-day log rotation explicitly skips `hh-forms`.
- The number lives in two places only: `RETENTION_DAYS` in `scripts/hh_answers_log.py` and the `case "$TIER"` block in `disk_cleanup.sh`. Change both together or the pair drifts apart.
- Read it with grep (`grep -n "вопрос\|ответ"`), not by loading the JSON.

## The journal is a file per day

Every line the form runner prints also lands in `logs/hh-forms/YYYY-MM-DD.log` with a UTC timestamp (`scripts/hh_log.py`), 120 days kept — the only log directory exempt from the global 7-day rotation. Read a day with `python3 scripts/hh_log.py tail` or just open the file — no filtering a giant log. Its text twin, the answer transcript for each run, sits in `logs/hh-forms/answers/<same day>/` and lives exactly as long.

- `state/forms/questions_log.jsonl` and `submissions.jsonl` stay as structured records and now carry `at`; the dated file is the human-readable trace of the same run.
- Journal what actually happened: `open attempt=N fields=M`, `section=… filled/chosen/missing`, `retry=… page_says=…`, `confirmed text=…`, `SUBMIT_UNCONFIRMED page_said=… flagged=[…]`, `HH_BROWSER_DENIED reason=…`.
- The browser lease is taken with owner `chats` (`scripts/hh_lease_chats.sh acquire chats`): the wrapper maps every HH profile to one browser and rejects any other owner name. A stale `hh-probe` lease is preempted automatically, so a probe never blocks a real run.
- Never let a silent `None` from the browser reach the log: `ab()` returns the wrapper's `HH_BROWSER_*` reason instead of empty output, so the journal says why the page did not load.
