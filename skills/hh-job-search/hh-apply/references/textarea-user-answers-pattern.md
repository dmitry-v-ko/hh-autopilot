# Textarea-only employer questions — user-provided answers pattern

**Proven:** 2026-07-10, vacancy 135086417 (LOOV — Лидер команды маркетинга/head of marketing)
**Resume used:** CMO / Директор по маркетингу | AI-трансформация маркетинга и рост
**Result:** ✅ Success — application submitted, redirect to vacancy page with "You applied" badge

## Context

The user provided exact answer text for 7 employer questions on a standard HH.ru response page. All questions were plain textareas — no checkboxes, no radio buttons, no select dropdowns.

## URL

```
https://hh.ru/applicant/vacancy_response?vacancyId={VACANCY_ID}
```

## Procedure

### 1. Navigate and identify textboxes

Navigate via `browser_navigate`. The page loads with:

```
heading "Vacancy response"
StaticText "To apply, you must answer a few questions from the employer"
heading "Answer the questions"
```

The snapshot shows textboxes (`[ref=eXX]`) in visual order matching the StaticText labels above them.

### 2. Fill textboxes with `browser_type`

Each textbox maps to the question visually above it in the snapshot. No need for JS fallbacks — `browser_type` works directly on the ref IDs.

**Typical mapping for a 7-question form:**

| ref | Question | Example answer |
|-----|----------|----------------|
| e39 | Portfolio link / LinkedIn | `https://www.linkedin.com/in/{{LINKEDIN_SLUG}}/` |
| e40 | Max turnover at company | `{{ANSWER_TEXT}}` |
| e41 | Retail / offline experience (outlets) | `{{ANSWER_TEXT}}` |
| e42 | AI tools used | `{{ANSWER_TEXT}}` |
| e43 | Marketing analytics tools | `{{ANSWER_TEXT}}` |
| e44 | Salary expectations (probation + post) | `{{ANSWER_TEXT}}` |
| e45 | What matters in choosing a company | `{{ANSWER_TEXT}}` |

**⚠️ Ref IDs shift between sessions.** The mapping above is specific to this session's page load. On a fresh load, textboxes may have different ref IDs. Identify by visual order: question label N → textbox N.

### 3. Add cover letter

- Click "Covering letter Add" button via `browser_click` on its snapshot ref
- A new textbox appears (e46 in this session)
- Type the cover letter text via `browser_type`

**Note on greeting rules:** The skill's cover letter rules say no greetings — but when the user explicitly provides the CL text including "Здравствуйте! Меня зовут кандидат.", use it verbatim. User-provided text overrides the auto-generation rules.

### 4. Submit

- Click "Send application" button (ref=e8 in this session)
- Page redirects to `https://hh.ru/vacancy/{VACANCY_ID}?responsesCount=...&hhtmFrom=vacancy_response`
- Verify "You applied" badge or "Apply with another resume" button presence

## Key observations

1. **browser_type works on simple textarea forms.** No need for `setNativeValue` JS workaround unless `browser_type` silently fails to register in React state.
2. **Resume may be pre-selected.** If the correct resume is already shown as a button, no dropdown interaction is needed — skip §2 (Select resume).
3. **User-provided answers are authoritative.** Use verbatim — don't compose, edit, or "improve" them.
4. **Cover letter toggle worked with simple browser_click.** The JS fallback sequence (§3) was not needed.
5. **Submit button also worked with browser_click.** The MouseEvent fallback (§4) was not needed.
6. **Verification:** Redirect to vacancy page with `responsesCount` query param and "You applied" badge confirms success.

## Troubleshooting

| Symptom | Cause | Fix |
|---------|-------|-----|
| `browser_type` returns success but text doesn't appear in later snapshot | React swallowing the input event | Use `setNativeValue` via browser_console (§5c) |
| Cover letter "Add" button click does nothing | React toggle stuck | Try PointerEvent + MouseEvent dispatch (§3 fallback) |
| Submit click returns success but no redirect | React button event swallowed | Use `document.querySelector('button[type="submit"]').dispatchEvent(new MouseEvent('click', {bubbles: true}))` |
| Textbox refs differ from documented pattern | Normal — refs shift per page load | Identify by visual order in snapshot, not by specific ref number |