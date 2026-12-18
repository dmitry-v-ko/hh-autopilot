# Scoring False Positives — Fixes Applied 2026-08-29

Two systemic false-positive bugs found and fixed in `score_titles.py` (at `/data/.hermes/profiles/orchestrator/skills/hh-job-search/hh-vacancy-monitor/scripts/score_titles.py`).

## Bug 1: Short abbreviations matching inside words

Short Cyrillic/Latin abbreviations (2-3 chars) in `AI_KW` used substring `in`. Matched inside longer words:

| Keyword | False match in | Example vacancy |
|---|---|---|
| `ии` | реализа**ции**, продук**ции** | «Менеджер по реализации рыбы» → ai=3 |
| `ai` | em**ai**l, ret**ai**l | Non-AI roles |
| `ml` | ht**ml**, x**ml** | Non-AI roles |
| `агент` | **агент**ство | Agency roles |

**Fix:** Short abbreviations in `AI_ABBREV` with `_re.search` word-boundary patterns. `агент` checks `"агентств" not in t and "агентск" not in t`.

**Impact:** 3 false-positive vacancies dropped from apply list.

## Bug 2: IC sales roles scoring as marketing matches

`MKTG_KW` contained `"продаж"` → +2 for any sales vacancy. «Менеджер по продажам ноутбуков» = `marketing=2` + `management=1` = 3.

Candidate's 8 CVs are ALL C-level/leadership. IC sales + CMO CV = absurd.

**Fix:** `PURE_SALES_RE = [r'менеджер по\s+\S*продаж']` → −2. Removed `"продаж"` from `MKTG_KW`.

**Result:** 12 IC sales roles dropped. Leadership sales («Руководитель отдела продаж») unaffected — scored by `LEAD_KW`.