# 2026-07-20: B2B Marketing Director CL (vacancy 135361911)

**Vacancy:** Директор по маркетингу/РОМ — Тим Паркс (B2B, industrial equipment)
**Company:** Промышленное теплотехническое оборудование (бойлеры) + производство мобильных стоек ограждения
**Resume used:** CMO (correctly pre-selected: "CMO / Директор по маркетингу | AI-трансформация маркетинга и рост")
**Experiment:** with_cl (random 0)

## What was different

This session is the **3rd documented case** of correct CMO resume pre-selection (out of 8 total observations). The canonical CMO resume was pre-selected from the start — no dropdown intervention needed.

## Flow summary

| Step | Detail |
|------|--------|
| Vacancy read | `browser_navigate` to vacancy URL — loaded instantly (warm session) |
| Response page | Navigated to `https://hh.ru/applicant/vacancy_response?vacancyId=135361911` — loaded instantly |
| Resume | Correct CMO variant pre-selected — no action needed |
| Employer questions | Generic "answer a few questions" text present, but `submit.disabled = false` and 0 form elements → no real questions |
| Cover letter toggle | "Add" button `[ref=e6]` — `browser_click` worked on first attempt |
| CL textarea | Appeared at `[ref=e26]` after toggle click |
| CL writing | Written to file → verified with `verify_cl.py --file /tmp/cl_text.txt` → ALL PASS → ready for `browser_type` |

## Cover letter: CRM-marketing focus for B2B industrial

The vacancy asked for a B2B marketing director who would:
- Build a marketing system with clear KPIs, reporting, and analytics
- Manage performance channels: SEO, Яндекс Директ, site analytics
- Develop CRM marketing and grow LTV
- Work with end-to-end analytics (from lead to payment to profit)

**Fact choice rationale:** The CRM automation fact (#2: 10x contacts, 3%→14% reply rate) was the best fit because:
- The vacancy explicitly asks for CRM marketing development and LTV growth
- CRM automation fact directly demonstrates systematic CRM work
- The role is about building systems, not one-off campaigns — CRM automation is a systems-level achievement
- Other facts (voice AI, WhatsApp, recruitment) are less relevant for a B2B industrial marketing director role

**CL (431 chars, ALL PASS on verify):**
```
Маркетолог-аналитик, построивший CRM-маркетинг с нуля и автоматизировавший процессы email-коммуникаций. Автоматизировал CRM-обогащение и email-рассылки — рост контактов в 10x, reply rate с 3% до 14%. Вашему бизнесу нужен системный маркетинг с KPI, сквозной аналитикой и CRM-маркетингом — это мой профиль. Выстрою управление маркетингом через цифры: контроль воронки, развитие performance-каналов и рост LTV через CRM-автоматизацию.
```

**4-element breakdown:**
1. **Who I am:** "Маркетолог-аналитик, построивший CRM-маркетинг с нуля и автоматизировавший процессы email-коммуникаций." — positions as a systems-builder, not a channel manager
2. **Key achievement:** CRM automation — 10x contacts, 3%→14% reply rate (fact #2)
3. **Why this role:** "Вашему бизнесу нужен системный маркетинг с KPI, сквозной аналитикой и CRM-маркетингом — это мой профиль." — directly mirrors the vacancy's stated needs (KPI, analytics, CRM)
4. **Value brought:** "Выстрою управление маркетингом через цифры: контроль воронки, развитие performance-каналов и рост LTV через CRM-автоматизацию." — connects to all 4 key areas from the vacancy

## Key takeaways for B2B marketing director CLs

- **CRM automation fact (#2)** is the strongest fit for B2B marketing director roles that emphasize systems, KPI, and CRM — even more than the voice AI agent fact (which is better for conversion-focused roles)
- **Positioning angle:** "systems builder / analyst" rather than "growth hacker" — B2B industrial companies want systematic marketing, not viral growth tactics
- **Performance channels mention** (SEO, Яндекс Директ) in the vacancy is a signal to include "performance-каналы" and "воронка" in the CL's value proposition, even if Candidate's direct experience is in AI/CRM — the CL bridges CRM automation to the vacancy's channel-management needs
- The "Add" cover letter toggle worked on first `browser_click` with no React issues — smooth flow