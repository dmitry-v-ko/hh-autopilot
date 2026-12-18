## Session: 2026-07-22 — Head of AI Visibility & Digital

**Vacancy:** 135471536 — Руководитель направления AI-видимости и цифрового авторитета бренда/ Head of AI Visibility & Digital
**Company:** Известный бренд кухонных товаров
**Salary:** от 200 000₽ после вычета налогов
**Resume used:** ai_lead ("AI Lead | Архитектор AI-автоматизаций бизнес-процессов")
**Experiment:** with_cl (overridden — vacancy explicitly requested info in response)

### Key observations

1. **Resume:** CMO was pre-selected — had to switch to ai_lead via dropdown. Clicking the button ref (e5) opened the dropdown. JS `opt.click()` on `[role="option"]` containing "AI Lead" worked.

2. **Employer questions:** The generic HH template ("To apply, you must answer a few questions from the employer") appeared, but `document.querySelector(...).disabled` returned `false` — no actual questions. Submittable as-is.

3. **Cover letter:** Textarea appeared after one browser_click on "Covering letter Add" ref. Direct toggle — no React stuck state.

4. **CL structure:** Addressed the Wikipedia question embedded in the vacancy text ("Почему Wikipedia не является главным фактором присутствия бренда в AI"). Wove the answer into element 3 of the 4-element structure.

5. **CL fact used:** AI content factory for Web3 (CAC $0.05, CTR 9.4%) — mapped to content authority/visibility context.

6. **Submit:** browser_click on "Send application" ref — immediate redirect to vacancy page with "You applied" badge. No React issues.

### Pitfall: sibling subagent file overwrite
The CL was written to `/tmp/cl_text.txt` (shared path). A sibling subagent overwrote it with English B2B SaaS content between write and browser_type. Had to re-write the file. Workaround: always use vacancy-unique path like `/tmp/cl_135471536.txt`.
