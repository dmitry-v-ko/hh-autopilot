# 2026-07-21: EdTech CMO — no_cl experiment success (vacancy 135443497)

**Vacancy:** CMO / Директор по маркетингу (EdTech IT) @ WebGears Services (CyberYozh Academy)
**Resume:** CMO (canonical, pre-selected correctly)
**Experiment:** no_cl (flip=1) — succeeded, no override needed
**Domain:** EdTech (информационная безопасность, интернет-разведка)

## Key observations

### Resume selection
- Correct canonical CMO resume was **pre-selected** (6th time out of 11 observations across 2026-07-13 to 2026-07-21):
  `button "CMO / Директор по маркетингу | AI-трансформация маркетинга и рост" [ref=e5]`
- No dropdown action needed

### Employer questions
- Generic HH template text: "To apply, you must answer a few questions from the employer"
- `button[type=submit].disabled` → `false` (enabled)
- `document.querySelectorAll('form... textarea, input:not([type="hidden"]), select').length` → 0
- Confirmed: no actual employer questions, generic template only — proceeded to submit directly

### no_cl experiment
- Flip result: 1 (no_cl)
- No explicit CL request in vacancy text → 50/50 experiment engaged
- Submit button was enabled → clicked directly without cover letter
- **Success:** redirected to vacancy page, "You applied" badge confirmed, "Apply with another resume" button visible
- No CL mandatory React validation triggered (contrast with 2026-07-17 Zabota.Travel / GymTeam failures)

### Vacancy profile
| Field | Value |
|-------|-------|
| Company | WebGears Services (CyberYozh Academy) |
| Position | CMO / Директор по маркетингу (EdTech IT) |
| Salary | from 3500 $/mo, after taxes |
| Format | Full-time, remote, 5/2 |
| Experience | 6+ years |
| Niche | Information security, internet intelligence education |
| Key requirements | 5+ yrs digital marketing in hard niches (ИБ, analytics, dev, B2B); strong analytical skills; team & contractor management; full marketing metrics stack (CAC, LTV, ROI, retention, churn); A/B testing; product positioning |
| Key skills listed | Unit-экономика, Маркетинговая стратегия, Маркетинговые метрики, Продуктовые метрики, A/B тесты, Анализ трафика, Маркетинговое планирование, Управление подрядчиками, Лидогенерация |

### Text snippet
```
Привет! Мы CyberYozh Academy - EdTech-проект, специализирующийся на быстрорастущей нише образования: информационная безопасность и интернет-разведка.
```

## What makes this distinct from existing references

- **First EdTech CMO application** in the reference library — existing references cover B2B industrial (2026-07-20), AI company CPO (2026-07-20), traveltech CPO (2026-07-21), Nexters gaming CMO (2026-07-16), and multi-vacancy batch (2026-07-16)
- **Cleanest no_cl flow yet** — correct resume pre-selected, no employer questions, no CL mandatory validation, submit on first click. Contrast with the 2026-07-17 GymTeam/Zabota.Travel pattern where CL mandatory React validation blocked submission
- CMO resume mapping for EdTech is straightforward (same as B2B marketing director pattern — CMO → marketing leadership positioning)
- No salary expectations or employer questions asked in the vacancy text

## Result

```json
{
  "status": "success",
  "vacancy_id": 135443497,
  "vacancy_title": "CMO / Директор по маркетингу (EdTech IT)",
  "company_name": "WebGears Services (CyberYozh Academy)",
  "cover_letter_used": "СL_СКИПНУТ_ЭКСПЕРИМЕНТ",
  "experiment_group": "no_cl",
  "resume_used": "cmo",
  "vacancy_text_read": true,
  "vacancy_text_snippet": "Привет! Мы CyberYozh Academy - EdTech-проект, специализирующийся на быстрорастущей нише образования: информационная безопасность и интернет-разведка.",
  "error_details": null
}
```
