# CPO at Travel Tech Company — Successful no_cl Experiment

**Session:** 2026-07-21, vacancy 135421621 (Директор по продукту (CPO) @ Travelata.ru)
**Resume used:** cmo ("CMO / Директор по маркетингу | AI-трансформация маркетинга и рост")
**Experiment group:** no_cl (successful — no CL written)

## Context

- **Company:** Travelata.ru — крупнейший в Рунете Интернет-магазин путешествий (3M+ users/month), Skolkovo resident, IT-accredited
- **Role:** CPO of the entire holding — strategic planning, product roadmap, KPI ownership (NPS, CSI, GMV, MAU, margin, CR), team development, time-to-market with CTO
- **Team size:** 300+ people
- **Experience required:** 6+ years, CPO experience from 3 years
- **Format:** Remote (with offices in Moscow, Sevastopol, Voronezh, Volgograd, Kazakhstan)
- **Salary:** Не указана (not specified)

## Key Differences from Previous CPO Pattern

| Aspect | Affilyx CPO (2026-07-20) | Travelata CPO (this session) |
|--------|--------------------------|------------------------------|
| Company type | AI-native B2C services (AI is the product) | Travel tech / e-commerce (AI is a tool, not the product) |
| AI requirement | N/A (AI-native company) | Explicitly required: "опыт использования и внедрения работы с AI инструментами внутри организации и продукте" |
| Experiment | with_cl (cover letter written) | no_cl (50/50 experiment, no cover letter) |
| CL mandatory? | CL was written | No mandatory CL — submit button enabled without CL |
| Flow | Full smooth (pre-selected resume + CL visible) | Full smooth (pre-selected resume + enabled submit button) |

## What Worked

1. **Correct CMO resume pre-selected** — "CMO / Директор по маркетингу | AI-трансформация маркетинга и рост" was the default on the response page. No dropdown action needed.
2. **No employer questions** — The "To apply, you must answer a few questions from the employer" was a generic HH template. `button[type=submit].disabled === false` confirmed no actual questions existed.
3. **no_cl experiment succeeded** — The 50/50 random outcome was `no_cl` (value 1). The submit button was enabled without CL. Clicking "Send application" succeeded on first click.
4. **Verification** — After submission, the vacancy page showed "You applied" badge and "Apply with another resume" button.

## Significance for the Pattern Library

- **CPO roles at non-AI-native companies** also use the CMO resume when the role is an executive/business-leader position with P&L ownership — even when the company is travel tech, not AI-native.
- **The AI tool experience requirement** in a non-AI company vacancy is a strong signal that the candidate's AI expertise is valued as a business tool, not as a primary profession. This is consistent with the CPO business-leader positioning.
- **no_cl can succeed on CPO roles** — the HH system does not require a cover letter for this vacancy. The 50/50 experiment can yield a successful no_cl outcome even on senior executive roles.
- **Smooth flow indicators:** Correct CMO pre-selected (~4th observed pre-selection out of ~10 response pages), no employer questions, no mandatory CL — all three smooth-flow conditions were met.

## Vacancy Text Snippet

```
Кто мы? Travelata.ru - крупнейший в Рунете Интернет-магазин путешествий с посещаемостью более чем 3 миллиона пользователей ежемесячно. Продаём Туры и Отели, а также у нас есть собственный туроператор
```

## Result JSON

```json
{
  "status": "success",
  "vacancy_id": 135421621,
  "vacancy_title": "Директор по продукту (CPO)",
  "company_name": "Travelata.ru (ООО Травелата)",
  "cover_letter_used": "CL_SKIPNUT_EXPERIMENT",
  "experiment_group": "no_cl",
  "resume_used": "cmo",
  "vacancy_text_read": true,
  "vacancy_text_snippet": "Кто мы? Travelata.ru - крупнейший в Рунете Интернет-магазин путешествий с посещаемостью более чем 3 миллиона пользователей ежемесячно. Продаём Туры и Отели, а также у нас есть собственный туроператор ",
  "error_details": null
}
```