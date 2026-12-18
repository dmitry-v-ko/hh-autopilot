# Apply Flow: 2026-07-16 — Nexters Global LTD

**Vacancy:** 135272779 — Head of Performance Marketing / Head of UA
**Resume:** cmo — "CMO / Директор по маркетингу | AI-трансформация маркетинга и рост"
**Experiment:** no_cl (50/50 flip = 1)

## Flow Trace

```
Step 0: Navigate to vacancy → page loads instantly (warm session) ✅
        Vacancy text: "Nexters — международная игровая компания..."
        Key details: Hero Wars: Dominion Era, $2.5B+ revenue, 7-figure monthly budgets, 70+ countries
        vacancy_text_snippet (first 200 chars): "Nexters — международная игровая компания, история которой началась еще в 2010 году. С тех пор мы успели запустить несколько успешных проектов и основательно вырасти. Сейчас в наших рядах больше 500 че"

Step 1: 50/50 flip → no explicit CL request in text → Math.random() = 1 → no_cl ✅

Step 2: Extract response URL → found via document.querySelector('a[href*="/vacancy_response?"]')?.href
        Navigate to: https://hh.ru/applicant/vacancy_response?vacancyId=135272779&employerId=9058498
        Page loads instantly ✅

Step 3: Check resume → pre-selected: "CMO / Growth Marketing for Crypto, Web3, Blockchain"
        WRONG variant — does NOT contain "Директор по маркетингу" or "AI-трансформация"
        → Need to switch

Step 3a: Click resume button [ref=e5] via browser_click → opens dropdown ✅
         (The button was a regular `<button>` element, not a `<div role="button">`)

Step 3b: Dropdown shows 7 options:
         1. "CMO / Growth Marketing for Crypto, Web3, Blockchain" [selected] — wrong
         2. "AI Lead | Архитектор AI-автоматизаций бизнес-процессов"
         3. "CMO / Директор по маркетингу | AI-трансформация маркетинга и рост" ⬅️ TARGET
         4. "AI Интегратор | Внедрение AI в бизнес-процессы | ИИ агенты, CRM, обучение команд"
         5. "Head of Brand & Communications | Creative Strategy Lead"
         6. "Коммерческий Директор, AI-эксперт"
         7. "Исполнительный директор (CEO)"

Step 3c: Select via JS: document.querySelectorAll('[role="option"]').forEach(opt => {
           if (opt.textContent.includes('Директор по маркетингу')) opt.click();
         });
         → Snapshot confirms button text changed to "CMO / Директор по маркетингу | AI-трансформация маркетинга и рост" ✅

Step 4: Cover letter → SKIPPED (no_cl experiment group) ✅

Step 5: Check submit button → document.querySelector('button[type="submit"]')?.disabled = false
        "To apply, you must answer a few questions from the employer" — generic HH template, no actual questions
        0 employer textareas, 0 inputs, 0 selects → submit enabled ✅

Step 6: Click "Send application" [ref=e7] via browser_click → success ✅

Step 7: Verify → redirected to https://hh.ru/vacancy/135272779?responsesCount=1000&responsesRequired=10
        Snapshot shows: "You applied" badge + "Apply with another resume" + "Chat" buttons ✅
```

## Key Takeaways

1. **Resume button was a `<button>` element**, not a `<div role="button">` — browser_click on the snapshot ref opened the dropdown directly. The skill's assumption that the trigger is always a `div[role=button]` is incorrect; it can be either type depending on HH's A/B test or page variant.

2. **Resume switching via `opt.click() on `[role="option"]` worked** — the same approach as documented in the skill. The dropdown closed automatically after clicking the option.

3. **No employer questions, despite the generic template text** — confirmed the skill's guidance: `button[type=submit].disabled` was `false`, meaning no actual questions existed. The "answer a few questions" text is a generic HH template.

4. **Submit via `browser_click` on the "Send application" button worked** — no JS fallback needed. The form was simple (no cover letter, no questions).

5. **50/50 no_cl experiment** — the flip was 1, so no cover letter was written or submitted. The application was accepted without one.

## Resume Variants Seen in Dropdown

| # | Text | Role |
|---|------|------|
| 1 | CMO / Growth Marketing for Crypto, Web3, Blockchain | Wrong CMO variant |
| 2 | AI Lead | Архитектор AI-автоматизаций бизнес-процессов | ai_lead |
| 3 | **CMO / Директор по маркетингу | AI-трансформация маркетинга и рост** | **Target cmo** |
| 4 | AI Интегратор | Внедрение AI в бизнес-процессы | ИИ агенты, CRM, обучение команд | ai_integrator |
| 5 | Head of Brand & Communications | Creative Strategy Lead | Other |
| 6 | Коммерческий Директор, AI-эксперт | Other |
| 7 | Исполнительный директор (CEO) | Other |