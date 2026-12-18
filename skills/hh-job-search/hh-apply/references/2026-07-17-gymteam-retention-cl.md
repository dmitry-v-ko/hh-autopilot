# 2026-07-17: GymTeam Retention Growth (vacancy 135324023) — mandatory-CL override + CMO CL

**Vacancy:** Руководитель направления Retention Growth @ GymTeam (B2C web & mobile app Health and Fitness, подписочная модель)
**Score:** 3
**Resume used:** CMO (canonical — pre-selected correctly)
**Experiment:** 50/50 → no_cl, **overridden** by HH mandatory-CL validation

## The pattern (2nd confirmation after Zabota.Travel)

The response page showed:
- `StaticText "A cover letter is mandatory for this vacancy"` — form-level label
- `textbox "Covering letter" [ref=e26]` — textarea already visible (no toggle needed)
- `button[type=submit].disabled === false` — submit button enabled
- No employer questions (0 form fields beyond CL)

**Attempt 1: no_cl submit** — `browser_click(@e6)` returned success, but page did NOT redirect. Vacancy page still showed "Respond" — application NOT registered. JS fallbacks (MouseEvent, scrollIntoView+click) also failed silently.

**Resolution:** Overrode no_cl → with_cl. Wrote a CL, typed via `browser_type`, submitted via `browser_click(@e6)`. Verified "You applied" badge on the vacancy page.

## Cover letter construction

**Role context:** Retention Growth, subscription product, CJM optimization, data-driven, LLM+SQL, AI tools, experiments
**Resume:** CMO (marketing + growth positioning)

**Chosen fact from allowed list:** Voice AI agent (Yandex Realtime API + RAG + CRM) — конверсия +19%, выручка +12%

**Why this fact:** Retention Growth requires CJM optimization and automation — the voice AI agent is a direct CJM/automation case. The +19%/+12% metrics speak to revenue growth from user-base work, which is the core KPI of the role.

**4-element structure:**

| Element | Text | Notes |
|---------|------|-------|
| 1. Who I am | Руководитель маркетинга с опытом роста retention и выручки через data-driven AI-автоматизацию. | Positions as marketing leader with retention/revenue growth |
| 2. Key achievement | Внедрил голосового AI-агента (Yandex Realtime API + RAG + CRM) — конверсия +19%, выручка +12%. | Voice AI agent fact — CJM/automation for revenue growth |
| 3. Why this role | Ваша задача — CJM платящего пользователя и рост выручки от продлений в подписке — моя экспертиза в воронках и автоматизации релевантна. | Direct connection: CJM + subscription revenue = voice AI + CRM expertise |
| 4. Value brought | Применю системный подход к аналитике, гипотезам и AI для ускорения роста retention и LTV. | Data + AI + hypothesis-driven approach (matches job requirements for experiments, analytics, LLM+SQL) |

**Full CL (415 chars, ALL PASS on verify_cl.py):**
```
Руководитель маркетинга с опытом роста retention и выручки через data-driven AI-автоматизацию. Внедрил голосового AI-агента (Yandex Realtime API + RAG + CRM) — конверсия +19%, выручка +12%. Ваша задача — CJM платящего пользователя и рост выручки от продлений в подписке — моя экспертиза в воронках и автоматизации релевантна. Применю системный подход к аналитике, гипотезам и AI для ускорения роста retention и LTV.
```

## Key takeaways

1. **2nd confirmation of the mandatory-CL override pattern** — the ``disabled=false`` but React rejects empty CL is a real, reproducible pattern (not a one-off fluke). First confirmed at Zabota.Travel (vac 135317720), now at GymTeam (vac 135324023).
2. **Retention/Growth role CL strategy** — the voice AI agent fact is the best match for retention/growth roles because it directly demonstrates CJM optimization and automation with revenue impact.
3. **CMO resume works for retention roles** — the canonical CMO resume was pre-selected correctly and the "marketing leader" positioning fits a retention growth role where the KPI is revenue from the user base.
4. **No employer questions** — the "answer a few questions" generic text was present, but `submit.disabled = false` and 0 form fields = no real questions. Form was submittable with just CL.