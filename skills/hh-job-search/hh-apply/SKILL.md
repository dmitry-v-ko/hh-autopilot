---
name: hh-apply
description: Compact, evidence-backed execution contract for one HH application.
---

# HH apply contract

`hh-runtime` is the sole browser authority: `hh-session-watchdog.sh -> agent-browser --profile /data/.hermes/profiles/orchestrator/.chrome-hh-apply`. Never create a second backend, CDP connection, JSON/session backup, session name, login flow, or credential copy.

The scheduler has already run canonical preflight. Its `PREFLIGHT_OK`, `SELECTED`, and `CONTEXT_READY` output are authoritative. Never run preflight again. Read exactly `/tmp/hh_apply_context.txt` once through terminal; never directly read Drive files, old sessions, references, full ledger, or unrelated files.

1. The selected Favorite is already open and already qualified by discovery. Do not re-score it or debate whether to apply. Read its complete vacancy description once through canonical agent-browser, then open the exact preflight `RESPOND_URL` once with the canonical apply profile. Do not click a potentially stale `RESPOND_BUTTON_REF`.
   - First line of `/tmp/hh_apply_context.txt` decides: `HH APPLICATION SKIP` means the vacancy demands a cover letter in English, and Candidate does not send those. Do not open the response form, do not write a letter, do not pick a resume: audit `status=skipped`, `submission_confirmed=false`, `reason=english_cover_letter_mandated` and stop. That audit is not a wasted slot; opening the form and reporting `blocked` afterwards is.
2. Select the exact HH resume ID and title from the evidence pack. Answer all required questions automatically from the pack and vacancy. Never invent facts. Do not change the resume's visibility settings. The generic HH text "To apply, you must answer a few questions from the employer" is not a question. If the form has no answer controls beyond resume, cover letter, and submit, record `employer_questions=none` and continue; never reinterpret vacancy-description requirements as form questions.
3. A cover letter is mandatory and is written only after step 1. Write 3-4 connected sentences in natural Russian, <=500 characters, and start immediately with the candidate's relevant fit — no greeting, no "откликаюсь на вакансию", no "меня заинтересовала вакансия", and no other meta-introduction. Use this order: relevant experience for this role -> one strongest evidence-backed achievement -> direct connection to the vacancy/company -> concrete value the candidate can bring. Do not open with the company name followed by a dash or a paraphrase of what the company does. Do not rewrite the vacancy, dump the resume, stack brands/metrics/abbreviations, mix in avoidable English jargon, or end with a generic promise such as "готов расти/выстроить/внедрить". Every claim must be traceable to the evidence pack. Read the draft once as the employer: it must clearly and naturally answer who the candidate is, why this experience fits this role, and what useful result is credible. Save the full vacancy text and draft to files, then run `verify_cl.py --file <draft> --title <exact title> --company <exact company> --vacancy <vacancy file> --evidence /tmp/cv_share/profile/context/`. Pass the evidence directory to the validator without opening or rereading its files; the bounded evidence pack is the only model context. Missing validator context is a failure. Revise once if needed; if it still fails, do not submit the application and audit `blocked: mandatory_cl_failed`. Fill the letter only after exit 0.
4. Submit once even if the form displays copy asking to change resume visibility. That copy is not a block while the form still offers an enabled submit action. Confirm the live success state (`You have applied`, `Вы откликнулись`, `Apply with another resume`, or `Откликнуться другим резюме`), then write exactly one terminal audit with `audit_log.py`: explicit status `submitted`, submission_confirmed `true`, resume_used, with_cl, cover_letter, evidence path, vacancy URL. Never omit status. `cover_letter` carries the letter TEXT; a path is accepted only while the file still reads, because a draft left in `cache/scratch` is removed by the `/tmp` prune and the journal then holds a letter nobody can prove — `audit_log.py` now exits 5 instead of writing such a row. One terminal audit per vacancy, written once: two rows six seconds apart look like a repeat application to the score.

A vacancy requirement absent from the evidence pack is not by itself a block: write a truthful letter from adjacent evidence without claiming that requirement. If an actual required response-form field cannot be truthfully completed or the letter field cannot be used, audit that vacancy as blocked with exact field/error and notify Candidate in Matrix. Do not retry it. If submission was attempted but the result is ambiguous or a browser/tool failure prevents live confirmation, audit status `retry` with submission_confirmed `false`; do not label it blocked. The next run retries it. Keep terminal output <=1k.

## External questionnaire handoff

When the employer answers with a link to an outside form (Google Forms, Яндекс Формы), that is not a block and not a `retry`: it is a different stage of the same application.

1. Audit the vacancy as `questionnaire` with the form URL and the role name taken from the vacancy title. Never mark it submitted.
2. Run `python3 scripts/hh_form_fill.py --url <form-url> --role "<role>" --sections 3` (lease first: `bash scripts/hh_lease_chats.sh acquire chats`). It selects the role, fills the identity block and everything covered by `state/forms/answers.json`, verifies each value by read-back, and stops with exit 3 plus a MISSING list.
3. Send Candidate only the MISSING questions, verbatim, and wait. Policy is `ask`: never invent an answer, never submit with "нет данных" to get past a required field.
4. After his answer, add rules to `state/forms/answers.json` (`match` keywords, `type` text|choice, exact option text), re-run the same command with `--submit`, and confirm by the "Спасибо, мы изучим анкету" page — not by the click. Each submitted form appends to `state/forms/submissions.jsonl`.
5. Re-running the command on an already submitted form must be skipped: check `state/forms/submissions.jsonl` for the URL first.

## Resume selector recovery

The current resume card can be a Magritte `DIV` with `role=button`, so a normal click may report success without opening the list. Do not repeat that click. Dispatch one scoped pointer sequence to the role button that contains `[data-qa="resume-title"]`, then take one interactive snapshot:

```javascript
(()=>{const t=Array.from(document.querySelectorAll('[role=button]')).find(x=>x.querySelector('[data-qa="resume-title"]'));if(!t)return 'missing';const b=t.getBoundingClientRect();t.focus();t.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,clientX:b.x+12,clientY:b.y+12}));t.dispatchEvent(new PointerEvent('pointerup',{bubbles:true,clientX:b.x+12,clientY:b.y+12}));t.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true,view:window,clientX:b.x+12,clientY:b.y+12}));return 'dispatched'})()
```

When the listbox appears, do not click the nested radio: HH reports success but does not change the resume. Dispatch one pointer sequence to the enclosing option whose text exactly matches `HH resume title` from the evidence pack:

```javascript
(()=>{const name='EXACT HH RESUME TITLE FROM THE EVIDENCE PACK';const t=Array.from(document.querySelectorAll('[role=option]')).find(x=>(x.innerText||x.textContent||'').trim()===name);if(!t)return 'missing';const b=t.getBoundingClientRect();t.focus();t.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,clientX:b.x+12,clientY:b.y+12}));t.dispatchEvent(new PointerEvent('pointerup',{bubbles:true,clientX:b.x+12,clientY:b.y+12}));t.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true,view:window,clientX:b.x+12,clientY:b.y+12}));return 'dispatched'})()
```

Replace only the `name` string with the exact pack title. Take one snapshot and verify the resume card changed to that exact title before evaluating any visibility warning.

## Cover-letter toggle recovery

On an international or English HH response form, the visible Covering letter Add button may ignore a normal agent-browser click. Do not retry it. Use the canonical browser command once with this scoped React event sequence, then snapshot once:

```javascript
(()=>{const b=[...document.querySelectorAll('button')].find(x=>/Covering letter.*Add/i.test(x.textContent));if(!b)return 'missing';const r=b.getBoundingClientRect();b.dispatchEvent(new PointerEvent('pointerdown',{bubbles:true,clientX:r.x+8,clientY:r.y+8}));b.dispatchEvent(new PointerEvent('pointerup',{bubbles:true,clientX:r.x+8,clientY:r.y+8}));b.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true,view:window,clientX:r.x+8,clientY:r.y+8}));return 'dispatched'})()
```

When the textarea appears, fill it with the native textarea prototype setter plus both input and change events; React otherwise may not register a Cyrillic letter. Then submit only after the letter is visibly present.

## Captcha invariant

A CAPTCHA gate on submit (`Please, confirm that you are not a robot`, `account-captcha-error`, `Invalid text. Please try again.`) is anti-bot transport, not a content block. Audit `retry` with `submission_confirmed false` and the exact captcha text in `block_detail`; never `blocked`, never `mandatory_*`. The vacancy stays in Favorites. Canonical preflight parks a vacancy after its second `retry` on an escalating cooldown (`RETRY_COOLDOWN_PARKED` on stderr): 6h at 2 attempts, 24h at 3, 72h at 4+. One captcha-gated Favorite must never consume every slot, because slots belong to fresh vacancies; a later slot retries it. Never attempt to solve, refresh away, or click through a captcha.

## Visibility-warning invariant

The text asking to make a resume visible is advisory, not a terminal error. Never change visibility, never audit `resume_visibility_hidden`, and never stop solely because that text is present. With the exact resume selected, continue through the normal form and submit once. Only a concrete post-click validation error may block the vacancy; record that exact error rather than inferring a visibility block.

## Resume identity invariant

If the evidence pack contains an HH resume ID, select that exact resume in the response form before continuing. A visibility warning from any selected resume does not authorize changing visibility and does not stop submission.

## Execution focus invariant

The preflight has already selected the next non-terminal Favorite. Do not list directories, inspect cron history, read the application ledger, or search for scripts. Execute only the browser steps above and the one audit command after a terminal outcome. Invoke the audit helper by absolute path:
`python3 /data/.hermes/profiles/orchestrator/skills/hh-job-search/hh-apply/scripts/audit_log.py`
Never prefix that command with `cd`, `&&`, or another shell command. If the audit helper reports an error, include the error in the final report and move on; do not investigate history.
