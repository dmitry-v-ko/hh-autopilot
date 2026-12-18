# 2026-07-21: BizDev / Country Manager at IT company (Karuna) — CMO resume, no_cl success (vacancy 135413447)

**Vacancy:** Business Development Manager / Country Manager @ Karuna
**Resume:** CMO (canonical, pre-selected correctly)
**Experiment:** no_cl (flip=1) — succeeded, no override needed
**Domain:** IT/Software company with large in-house marketing department (80+ people)

## Key observations

### Resume selection
- Correct canonical CMO resume was **pre-selected**:
  `button "CMO / Директор по маркетингу | AI-трансформация маркетинга и рост" [ref=e5]`
- No dropdown action needed

### Employer questions
- Generic HH template text: "To apply, you must answer a few questions from the employer"
- `button[type=submit].disabled` → `false` (enabled)
- `document.querySelectorAll('form... textarea, input:not([type="hidden"]), select').length` → 0
- Confirmed: no actual employer questions, generic template only

### no_cl experiment
- Flip result: 1 (no_cl)
- No explicit CL request in vacancy text → 50/50 experiment engaged
- Submit button was enabled → clicked directly without cover letter
- **Success:** redirected to vacancy page, "Apply with another resume" and "Chat" buttons visible
- No CL mandatory React validation triggered

### CMO resume mapping rationale
This is a **non-obvious mapping** worth documenting. The role title is "Business Development Manager / Country Manager", not a marketing title, but:

1. **The company (Karuna)** is an IT/software company (since 2015) with a **marketing department of 80+ people** — marketing is core to their business
2. **Role responsibilities** include: defining GEO development vectors, planning KPIs, coordinating with Partner Program / Perform / Acquisition teams, reporting to **CMO and top management**
3. **Requirements** explicitly demand: experience as regional director or **marketing director**, deep understanding of digital marketing (media buying, partner programs, brand awareness, retention, SMM, SEO, SERM), experience managing investment budgets
4. **The role reports to CMO** — it's a senior marketing-commercial leadership position

The auto-detect rule `Marketing/growth/CMO/CRM/retention/product marketing → cmo` doesn't cover "BizDev" or "Country Manager" titles, but the role content clearly maps to CMO resume.

### Vacancy profile

| Field | Value |
|-------|-------|
| Company | Karuna (IT-software company, est. 2015) |
| Position | Business Development Manager / Country Manager (BizDev Geo Manager) |
| Salary | Not set |
| Format | Full-time, 5/2, at employer's location / remote / hybrid |
| Experience | 3-6 years |
| Location | Saint Petersburg or remote |
| Niche | Software, mobile apps, monitoring, antifraud, media libraries, marketing, customer service |
| Key requirements | 3+ yrs as regional/marketing director; B2C/SaaS product experience; digital marketing expertise (media buying, partner programs, brand awareness, retention, SMM, SEO, SERM); distributed team management; fluent English + Russian |
| Key responsibilities | GEO direction, KPI planning, coordinating Partner Program/Perform/Acquisition, reporting to CMO & top management, competitor analysis, cross-team communication (Product, Design, Payments) |
| Key skills listed | Business Development, Управление командой |

### Text snippet
```
Каруна — это сообщество, где твои идеи становятся IT-проектами. С 2015 года мы создаём софт, мобильные приложения, инструменты мониторинга, антифрод-продукты, медиабиблиотеки, крутой маркетинг и клиентский сервис.
```

## What makes this distinct from existing references

- **First BizDev/Country Manager role** applied with CMO resume — extends the cross-role CMO mapping beyond pure marketing titles (CMO, marketing director) and agency CEO roles into commercial-marketing hybrid roles at IT companies
- **Non-obvious CMO mapping** — the title "Business Development Manager / Country Manager" would not trigger the existing auto-detect rules, but the role content clearly requires marketing leadership experience
- Serves as a precedent for: any commercial leadership role at an IT company with a large marketing department where the position reports to CMO and requires deep digital marketing expertise

## Result

```json
{
  "status": "success",
  "vacancy_id": 135413447,
  "vacancy_title": "Business Development Manager / Country Manager",
  "company_name": "Karuna",
  "cover_letter_used": "СL_СКИПНУТ_ЭКСПЕРИМЕНТ",
  "experiment_group": "no_cl",
  "resume_used": "cmo",
  "vacancy_text_read": true,
  "vacancy_text_snippet": "Каруна — это сообщество, где твои идеи становятся IT-проектами. С 2015 года мы создаём софт, мобильные приложения, инструменты мониторинга, антифрод-продукты, медиабиблиотеки, крутой маркетинг и клиентский сервис.",
  "error_details": null
}
```