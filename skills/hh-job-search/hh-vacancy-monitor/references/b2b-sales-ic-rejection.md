# B2B Sales IC Rejection — Non-Tech Companies

## Pattern

B2B sales manager titles at non-tech, non-AI companies consistently score **Score 3 / `cmo`** via the title-only pipeline (`has_mktg and has_lead` → `cmo`), but are rejected at individual page review because they are IC sales roles at irrelevant companies.

## Confirmed Cases

### Case 1: Менеджер по продажам B2B (серверное и компьютерное оборудование)
- **Vacancy:** 134037574 @ Альфа Контакт (hardware import)
- **Date:** 2026-07-04 07:58 CET
- **Score:** 3 / cmo
- **Rejection reasons:** IC-level account manager, non-tech hardware company, AI mention only tangential in parentheses
- **Fix:** Downgrade to Score 0-1 when AI mention is only a tangential product attribute

### Case 2: Менеджер по продажам B2B (Проект «Робот Володя»)
- **Vacancy:** 135258230 @ Тюрин Пётр (IE — individual entrepreneur)
- **Date:** 2026-07-16 08:01 CET
- **Score:** 3 / cmo
- **Rejection reasons:**
  - IC-level role (1-3yr experience, cold outreach, full-cycle B2B sales)
  - Base salary: 20K fixed + 20K KPI + commission (90-300K range) — well below 199K threshold
  - Non-tech company: individual entrepreneur running a robot entertainment project
  - Civil law contract (self-employed/IP), not standard employment
  - Zero AI/tech/marketing angle

## Common Signals for Rejection

| Signal | Check |
|---|---|
| Company type | IE (individual entrepreneur) vs OOO (LLC) — IEs are almost always non-relevant |
| Salary structure | Low base + commission (e.g., 20K fixed) — IC compensation, not leadership |
| Experience | 1-3 years — IC level, not senior leadership |
| Domain | Robot entertainment, hardware sales, construction — no AI/tech/marketing |
| Legal form | Civil law contract — not standard employment |

## Fix

During individual page review of any Score 3 candidate containing "менеджер по продажам" or "B2B" in the title:

1. Check company type (IE vs OOO) — IE = strong rejection signal
2. Check salary structure — low base + commission = IC sales compensation
3. Check experience requirement — 1-3yr = IC level
4. Check company sector — non-tech, non-AI = reject
5. Check legal form — civil law contract = reject

If 2+ signals fire, downgrade to Score 0-1 regardless of title score.