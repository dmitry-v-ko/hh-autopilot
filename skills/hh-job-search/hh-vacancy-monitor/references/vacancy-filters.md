# Individual Vacancy Page Filters

Проверять перед откликом — каждый фильтр применяется последовательно. Если любой фильтр срабатывает → reject.

## 1. Salary
Reject only if entire range < 199K RUB (keyword search) / 174K (by_resume).

## 2. Employment type — project/one-time task
If the vacancy header shows "Project or one-time task" (проектная работа / разовое задание) instead of "Full-time employment", reject regardless of title score.

## 3. Salary not set + non-standard business model
If salary shows "The salary not set" AND the description reveals a partnership/referral program, affiliate model, or commission-only arrangement with no base salary, reject.

## 4. Salary not set + IC junior role
If salary shows "The salary not set" AND the role is clearly IC-level (1-3yr experience, no team management) with a standard employment model, reject.

## 5. Salary not set + leadership role (proceed)
If salary shows "The salary not set" but the role IS leadership-level (3+yr experience, team management, strategy ownership), proceed.

## 6. Part-time + commission-only (no base salary)
Reject "Part-time job" where description reveals commission-only compensation and no base salary guarantee.

## 7. Work format
Reject hybrid/office, accept remote. "Remotely or hybrid" → proceed.

## 8. РФ/РБ location restriction
Grep description for "не можем рассмотреть", "Russia not eligible".

## 9. Foreign language requirements
If the vacancy explicitly requires a language Candidate doesn't speak (beyond Russian/English), reject.

## 10. Role seniority level (IC vs leadership)
If the role is full-cycle IC with no team management responsibility, reject.

## 11. Industry / company sector — НЕ ФИЛЬТРОВАТЬ
**Единственное исключение: медицина и девелопмент/строительство.**

Fashion, education, non-tech, physical goods, debt collection, financial services, HoReCa, логистика, ритейл, beauty, entertainment, iGaming, defense — всё НОРМ. Не отфильтровывать по индустрии.

## 12. IT Ops / Infrastructure leadership
Roles like "Руководитель эксплуатации / IT-инфраструктуры" are pure IT infrastructure management (SRE, telephony, system admin, tech support). Reject regardless of score or company prestige — zero AI/marketing/growth content.

## 13. EdTech digital transformation — Score 0 blind spot
Titles like "Руководитель управления цифрового и технологического развития" @ EdTech score Score 0 but may be digital transformation / AI leadership roles. Always check description on Score 0-1 titles at EdTech/digital education companies.

## 14. Pre-application required test
If vacancy requires a timed test before responding: proceed if Score ≥ 3 and domain matches AI/marketing/business. Reject if niche domain or borderline Score. Pass to user for manual handling since tests require interactive completion.