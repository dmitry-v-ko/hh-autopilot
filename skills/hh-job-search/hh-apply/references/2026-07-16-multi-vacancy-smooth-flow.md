# Apply Flow: 2026-07-16 — 3-Vacancy Batch (Consistent Pattern)

**Session:** 3-vacancy batch applying `cmo` resume to all three
**Resume used:** cmo — "CMO / Директор по маркетингу | AI-трансформация маркетинга и рост"
**Experiment:** All 3 got `with_cl` (50/50 flip = 0 for all)

## Vacancies

| # | ID | Title | Company | CL Language |
|---|-----|-------|---------|-------------|
| 1 | 135277174 | Коммерческий директор / Head of Sales (Antifraud & Ad Verification, AdTech) | ADMON | Russian (395 chars) |
| 2 | 135277437 | Head of Business Development (Global, Performance marketing/AdTech/MarTech) | Magnetto.com | **English** (417 chars) |
| 3 | 135279825 | Growth Manager | Brickworks Games LTD | Russian (392 chars) |

## Flow Trace (identical across all 3)

```
Step 0: Read vacancy via curl + Python HTML parser (cold-start bypass) ✅
Step 1: Navigate to /applicant/vacancy_response?vacancyId={ID} → loads instantly (warm session) ✅
Step 2: Check resume → pre-selected "CMO / Growth Marketing for Crypto, Web3, Blockchain" ❌
         → WRONG variant on ALL 3 response pages
Step 2a: Click resume button [ref=e5] via browser_click → opens dropdown ✅
Step 2b: Click option "CMO / Директор по маркетингу | AI-трансформация маркетинга и рост" [ref=e7]
         via browser_click → switches correctly ✅
Step 3: Check submit button → disabled=false (no actual employer questions) ✅
Step 4: Click "Covering letter Add" [ref=e6] via browser_click → toggle opens ✅
Step 5: browser_type CL text into textbox [ref=e26] → text persists ✅
Step 6: Click "Send application" [ref=e6/e7] via browser_click → success ✅
Step 7: Navigate to vacancy → "You applied" + "Apply with another resume" confirmed ✅
```

## Key Takeaways

### 1. Wrong CMO variant is now the EXPECTED default
All 3 response pages had the wrong "CMO / Growth Marketing for Crypto, Web3, Blockchain" pre-selected. Combined with the 2026-07-16 Nexters session (also wrong), and the 2026-07-14 session (also wrong), the correct CMO being pre-selected (2026-07-13) is the clear exception. **Always plan to switch resumes.**

### 2. Drodown options are stable across sessions
The same 7 options in the same order appeared on all 3 response pages:
  1. "CMO / Growth Marketing for Crypto, Web3, Blockchain" [wrong default]
  2. "AI Lead | Архитектор AI-автоматизаций бизнес-процессов"
  3. "CMO / Директор по маркетингу | AI-трансформация маркетинга и рост" [TARGET]
  4. "AI Интегратор | Внедрение AI в бизнес-процессы | ИИ агенты, CRM, обучение команд"
  5. "Head of Brand & Communications | Creative Strategy Lead"
  6. "Коммерческий Директор, AI-эксперт"
  7. "Исполнительный директор (CEO)"

The target option is always #3, and `browser_click` on the option's `[role="option"]` ref works reliably.

### 3. No employer questions on any of the 3
"To apply, you must answer a few questions from the employer" text appeared on all 3 pages, but `button[type=submit].disabled` was `false` on all 3 — confirming no actual questions existed. The text is a generic HH template.

### 4. CL toggle always responded to browser_click
All 3 "Covering letter Add" buttons responded immediately to `browser_click` on the snapshot ref. The previously-observed broken toggle (2026-07-09) may be a rare Browserbase session issue.

### 5. English CL for Magnetto (vacancy 135277437)
The vacancy was fully English (global digital marketing agency). CL was written in English per Rule 4. The `verify_cl.py` script's `russian_language` check failed (expected — no Cyrillic), so verification was done manually. All other checks passed.

### 6. Toggle ref was consistently @e6
On all 3 response pages, the cover letter toggle was at ref=e6 (before opening the dropdown) and the send button was at ref=e7. After the dropdown was opened and closed, the toggles shifted to @e6 for send button as well. The CL textarea appeared at ref=e26 on all 3.

## CLs Used

### Vacancy 1 (ADMON) — Russian
```
Руководитель с опытом внедрения AI-решений, увеличивших конверсию и выручку бизнеса. 
Внедрил голосового AI-агента (Yandex Realtime API + RAG + CRM) — конверсия +19%, выручка +12%. 
Admon выходит на этап кратного роста коммерции — мой опыт построения систем продаж через AI-автоматизацию релевантен. 
Выстрою прогнозируемую систему продаж с KPI, процессами и командой для устойчивого роста выручки.
```

### Vacancy 2 (Magnetto) — English
```
Revenue-focused leader who drove measurable business growth through AI-powered automation. 
Implemented a voice AI agent (Yandex Realtime API + RAG + CRM) — +19% conversion, +12% revenue. 
Magnetto is building new global business lines — my experience scaling commercial systems through AI automation fits. 
I will apply data-driven portfolio decisions to identify, validate, and scale high-potential growth initiatives.
```

### Vacancy 3 (Brickworks) — Russian
```
Маркетолог с опытом AI-автоматизации, ускорившей рост конверсии и выручки. 
Внедрил голосового AI-агента (Yandex Realtime API + RAG + CRM) — конверсия +19%, выручка +12%. 
Brickworks запускает non-gaming продукты и ищет data-driven growth через web-to-web воронки — мой опыт CRM-автоматизации дал 10x рост контактов. 
Применю системный подход к гипотезам и A/B-тестам для нахождения точек роста.
```