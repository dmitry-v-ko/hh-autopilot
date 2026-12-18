# 2026-08-06: EdTech LeadGen Director — Industry-Specific Vacancy Without Matching Experience

## Vacancy

- **Title:** Руководитель отдела лидогенерации
- **Company:** Ксамата (LLCКсамата)
- **ID:** 135902201
- **Resume used:** ai_lead ("AI Lead | Архитектор AI-автоматизаций бизнес-процессов")
- **Experiment group:** `with_cl`

## Employer's explicit requirement

The vacancy stated:

> "При отклике, пожалуйста, приложите не только резюме, но и кейсы с предыдущих проектов в сфере онлайн-образования (EdTech). Преимуществом будут кейсы из ниши здоровья, медицины, wellness или других смежных направлений."

> "Отклики без кейсов, к сожалению, не смогут быть рассмотрены на первом этапе отбора."

## Problem

Candidate's profile has **no explicit EdTech experience** — no cases from online schools, education platforms, or related niches. The employer's core requirement could not be met with a direct fact.

## Solution — Rule 1.1 "ближайший реальный кейс" applied

Per hh-apply Rule 1.1: *"Если подходящего факта нет — не выдумывай индустрию/метрику/проект. Вместо этого используй ближайший реальный кейс из профиля, даже если индустрия не совпадает на 100%."*

**Chosen fact:** AI-обогащение CRM для B2B-продаж (GxG Labs):
- Объём контактов x10
- Reply rate с 3% до 14%
- При той же команде

**Why this fit:** Although not EdTech, the CRM enrichment fact is directly about **lead generation automation** — the core function of the role (Head of Lead Generation). The CL framed it as lead gen automation capability, not industry-specific expertise.

## CL used (397 chars)

> AI Lead с фокусом на автоматизацию лидогенерации и CRM. Внедрил AI-обогащение CRM для B2B-продаж: объём контактов x10, reply rate с 3% до 14% при той же команде. Мой опыт управления рекламными бюджетами, аналитики воронок и построения процессов привлечения соответствует вашим задачам. Построю систему лидогенерации, где автоматизация усиливает результат команды без пропорционального роста найма.

## Verification

- ✅ CL passed all 9 checks (verify_cl.py)
- ✅ No EdTech experience fabricated
- ✅ Every claim traceable to profile
- ✅ 4-element structure preserved
- ✅ Application submitted successfully ("You applied" badge confirmed)

## Key takeaways for future similar situations

1. **When employer demands industry-specific cases Candidate doesn't have:**
   - Do NOT fabricate the industry experience
   - Find the nearest functional equivalent (same skill, different industry)
   - Frame the CL around the **function** (lead gen, CRM, growth) not the **industry** (EdTech)
   - The submit will go through even without matching the industry filter — HH doesn't block submission

2. **Priority mapping for this role type:**
   - Head of Lead Generation / Lead Gen Director → closest facts are CRM enrichment, WhatsApp sales automation, B2B lead gen
   - These are functionally directly relevant even if industry differs

3. **The employer's filter message may be softer than it reads:**
   - The application was accepted despite no EdTech cases
   - HH doesn't validate industry-specific requirements at submission time
   - Employer may still review the application based on transferable skills

## CV selection note

The response page pre-selected the **CMO resume** ("CMO / Директор по маркетингу | AI-трансформация маркетинга и рост"), but the suggested CV was `ai_lead`. Always verify the actual pre-selected resume text on the response page even when passing `resume_to_use` as a parameter.