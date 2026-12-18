# Skyeng Senior Product Manager — EdTech PM with CMO resume

**Date:** 2026-07-23
**Vacancy:** 135511937 — Senior Product Manager, Skyeng (EdTech)
**Resume used:** `cmo` ("CMO / Директор по маркетингу | AI-трансформация маркетинга и рост")
**Experiment:** `with_cl` (mandatory CL per HH validation)
**Result:** ✅ success

## Pattern

**Senior Product Manager at EdTech/large-audience digital product company requiring AI tooling experience** → use **`cmo`** resume, position as **product leader with AI-driven growth metrics**.

### Why CMO resume for this PM role

Skyeng's requirements explicitly included:
- "Работа с AI как с инструментом ускорения" (AI as acceleration tool)
- "Опыт активного использования AI-инструментов, в том числе Cursor и LLM-агентов"
- Key metrics: LTV, retention, conversion, GMV, contribution
- Unit economics: CAC, LTV, payback, contribution

The CMO resume's business-leader positioning with AI growth metrics maps directly to a PM role focused on measurable product growth through AI. The voice AI agent fact (+19% conversion, +12% revenue) is a perfect product growth case study.

### Cover letter structure

| Element | Content |
|---------|---------|
| Кто я | Product leader with AI-driven product growth results |
| Достижение | Voice AI agent: +19% conversion, +12% revenue |
| Почему роль | Skyeng's focus on AI as acceleration tool + LTV/retention/conversion metrics matches candidate's focus |
| Ценность | Systematic approach to product growth through AI automation and data-driven hypotheses for EdTech audience |

### Employer questions

1. **Q1: "Расскажите про результат роста вашего продукта, которым гордитесь?"**
   → Voice AI agent: +19% conversion, +12% revenue (same fact as CL element 2)
2. **Q2: "Укажите, пожалуйста, ваши зарплатные ожидания."**
   → 300 000 - 400 000 руб. (remote format)

### Flow details

1. **Vacancy page** loaded via `browser_navigate` — no cold-start timeout
2. **"Respond" button** clicked but didn't trigger modal → extracted href via `browser_console` → navigated directly to `https://hh.ru/applicant/vacancy_response?vacancyId=135511937&employerId=1122462`
3. **Response page** loaded successfully — showed "To apply, you must answer a few questions from the employer" (and questions were actually rendered)
4. **Resume** pre-selected wrong: "CMO / Growth Marketing for Crypto, Web3, Blockchain" → `browser_click` on button opened dropdown → clicked correct option "CMO / Директор по маркетингу | AI-трансформация маркетинга и рост"
5. **Cover letter** textarea already visible in DOM (no toggle needed) — typed via `browser_type`
6. **Employer questions** — 2 textareas, visible in DOM, typed via `browser_type`
7. **Submit** — `browser_click` returned success but didn't submit → JS `MouseEvent('click', {bubbles: true, cancelable: true, view: window})` on `button[type="submit"]` worked
8. **Verification** — navigated to vacancy page → "You applied" badge + "Apply with another resume" + "Chat" buttons

### Form reset (second attempt)

After navigating back to the response page (first submit attempt failed):
- Resume reverted to wrong "CMO / Growth Marketing for Crypto, Web3, Blockchain"
- Employer question textareas cleared
- Cover letter text **retained** (proves HH preserves CL across page reloads)
- `browser_click` on the `<button>` resume selector **did not open** the dropdown → needed JS `MouseEvent` dispatch to trigger it

### Key takeaways

- **browser_click on `<button>` resume selector works on first attempt, may fail after form reset** — use JS `MouseEvent` fallback on retry
- **Cover letter text persists across page reload** — don't retype it if the form resets
- **Employer questions rendered properly** (not the "generic template" pitfall) — 2 textareas, no radios/checkboxes
- **`button[type=submit].disabled === false`** — employer questions were genuinely submittable (not blocking)
- **Submit required JS MouseEvent dispatch** — `browser_click` was silently swallowed by React's synthetic event system