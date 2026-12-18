# Curl-Based Template JSON Extraction (browser dead)

**When to use:** Browser is completely dead (ERR_TUNNEL_CONNECTION_FAILED on both hh.ru AND example.com) but curl still returns HTTP 200 on individual vacancy pages. The `<template>` tag JSON contains all structured fields server-rendered and complete, bypassing Magritte's client-side DOM rendering.

**What you can extract reliably:**
- `vacancyView.workFormats` — ON_SITE, REMOTE, HYBRID
- `vacancyView.compensation` — from/to/currency/gross structured salary
- `vacancyView.company.name` — employer name
- `vacancyView.workExperience` — between1And3 / between3And6 / moreThan6
- `applicantVacancyResponseStatuses[ID]` — test required, letter config, resume pre-check
- `userTestPresent` — boolean (required test)
- `employment.@type` — FULL / PROJECT / PART_TIME
- `workFormats` — array showing which formats are available
- `usedResumeIds` — empty array = not applied yet

## Extraction pattern

```python
import re, html, json

with open('/tmp/vacancy_page.html', 'r') as f:
    raw = f.read()

# Find the big template tag (page state JSON)
for m in re.finditer(r'<template[^>]*>(.*?)</template>', raw, re.DOTALL):
    decoded = html.unescape(m.group(1))
    try:
        data = json.loads(decoded)
    except json.JSONDecodeError:
        continue
    
    # ← This is the one — large JSON with vacancyView key
    view = data.get('vacancyView', {})
    if not view:
        continue
    
    work_formats = view.get('workFormats', [])  # ['ON_SITE', 'REMOTE']
    compensation = view.get('compensation', {})  # {'noCompensation': {}} or {'from': N, 'to': N, 'currency': 'RUR'}
    company = view.get('company', {})             # {'name': 'БКС IT & Digital', ...}
    experience = view.get('workExperience', '')   # 'moreThan6'
    
    # Also from data root
    statuses = data.get('applicantVacancyResponseStatuses', {}).get(str(vid), {})
    test_required = statuses.get('test', {}).get('required', False)
    letter_max = statuses.get('letterMaxLength', 0)
    
    print(f"Company: {company.get('name', 'N/A')}")
    print(f"Work formats: {work_formats}")
    print(f"Compensation: {compensation}")
```

## Proven

2026-07-15 13:00 CET: vacancy 134177107 @ БКС IT & Digital — extracted all fields above via curl with template parsing. Compensation showed `{noCompensation: {}}` (salary not set), work formats were `[ON_SITE, REMOTE]`, experience `moreThan6`, company `БКС IT & Digital`.
