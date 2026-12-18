# INЖИР Partner Referral Apply (2026-08-06)

**Vacancy:** Директор по маркетингу / Партнёр по рекомендациям
**Company:** INЖИР (B2B marketplace growth services)
**Vacancy ID:** 135717003
**Resume used:** cmo ("CMO / Директор по маркетингу | AI-трансформация маркетинга и рост")
**Experiment:** with_cl (50/50 flip: 0)

## Key observations

### Resume pre-selection
- CMO resume was pre-selected correctly: "CMO / Директор по маркетингу | AI-трансформация маркетинга и рост"
- No dropdown interaction needed

### Cover letter
- "Add" toggle button (ref=e6) worked on first click
- Textarea appeared and accepted text via `browser_type`

### Submit button variant
- The submit button had `data-qa="vacancy-response-submit-popup"` (NOT `data-qa="vacancy-response-submit"` as might be expected)
- It was a `<button>` element, not an anchor
- `disabled: false` — enabled immediately
- No employer questions rendered despite "answer a few questions" generic template text

### Employer questions check
- "answer a few questions" text was **generic HH template** — confirmed by submit being enabled and zero question elements in DOM
- Submit button had `ariaDisabled: null`

### Flow
1. Navigated to vacancy page → read description
2. Extracted response URL via `browser_console` — found respond link: `a[data-qa="vacancy-response-link-top"]` → href with employerId
3. Navigated directly to response page
4. Clicked "Add" cover letter toggle
5. Typed CL into textarea (ref=e28)
6. Clicked "Send application" (found via JS: `button[data-qa="vacancy-response-submit-popup"]`)
7. Confirmed: page redirected to vacancy with "Apply with another resume" and "Chat" buttons — application registered

### Confirmation signals
- URL redirect: `https://hh.ru/vacancy/135717003?responsesCount=1000&responsesRequired=10&hhtmFrom=vacancy_response`
- "Apply with another resume" and "Chat" buttons visible