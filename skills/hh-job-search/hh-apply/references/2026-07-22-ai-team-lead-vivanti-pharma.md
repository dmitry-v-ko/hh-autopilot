# AI Team Lead — Pharma/Healthtech AI (Vivanti / ALP GROUP)

**Date:** 2026-07-22  
**Vacancy:** 135467605 — AI Team Lead / Руководитель группы ИИ разработки  
**Company:** Vivanti (part of ALP GROUP) — AI products for pharma/healthcare  
**Resume:** ai_lead ("AI Lead | Архитектор AI-автоматизаций бизнес-процессов")  
**Experiment:** no_cl (random flip = 1, successful)

## Role summary

- Lead cross-functional dev team (8+ people, PMs, Frontend/Backend/DevOps/AI engineers)
- Product vision, roadmap, architecture decisions for AI products
- Client consulting, presentations to C-level and non-technical stakeholders
- Pharma/health-tech experience is a plus but not required
- English B2/C1
- Remotely or hybrid (Moscow)

## Flow trace

1. **Vacancy page** — loaded via `browser_navigate` on first attempt (no cold-start timeout). Full text rendered server-side.

2. **Response page** — loaded on first `browser_navigate` to `https://hh.ru/applicant/vacancy_response?vacancyId=135467605` (no timeout).

3. **Resume selection** — CMO resume was pre-selected (the canonical "CMO / Директор по маркетингу | AI-трансформация маркетинга и рост" variant). Switched to ai_lead:
   - `browser_click(@e5)` on the resume button → dropdown opened
   - `browser_click(@e6)` on the option "AI Lead | Архитектор AI-автоматизаций бизнес-процессов" → selection confirmed in snapshot

4. **Employer questions** — "To apply, you must answer a few questions from the employer" text shown, but `document.querySelectorAll('form[name="vacancy_response"] textarea, input:not([type="hidden"]), select').length` returned 0. Submit button was **enabled** (disabled=false). Generic HH template — no actual questions. Proceeded without filling.

5. **Cover letter** — skipped (no_cl experiment). No "A cover letter is mandatory" indicator on the page.

6. **Submit** — `browser_click(@e7)` on "Send application" → immediate redirect to `https://hh.ru/vacancy/135467605?responsesCount=1000&...`

7. **Verification** — "You applied" badge visible, "Apply with another resume" and "Chat" buttons present.

## Key observations

- **Company name duality:** The vacancy page showed "ALP GROUP" as the employer image alt text, but the description named the company "Vivanti" (brand/division name). HH may show the parent legal entity while the job description uses the product brand.
- **Pharma/healthtech AI leadership** — the role requires managing AI engineers AND consulting pharma clients. This is a good fit for the ai_lead resume with its AI-agent implementation and CRM automation track record.
- **Clean no_cl flow** — no mandatory CL, no employer questions, pre-selected wrong resume but easily switched via dropdown. Submit worked on first click — one of the cleanest flows.