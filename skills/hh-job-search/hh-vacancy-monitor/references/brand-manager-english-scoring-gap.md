# Brand Manager (English) — scoring gap

## Observation

**2026-07-21 20:00 CET** — vacancy ID 134935411, title "Brand Manager Beverages" (For You second pass, Karuna context).

The skill documents: `"Бренд-менеджер" / "Brand Manager" → Score 3-4, NOT score 0-1`.

However, `score_titles.py` returned **Score 2** for "Brand Manager Beverages".

## Root cause hypothesis

The v2.32.0 fix for Brand Manager scoring may be **language-specific**: it matches Cyrillic `"Бренд-менеджер"` but not English `"Brand Manager"`. Alternatively, the word "Beverages" may trigger an FMCG/food/drink domain demotion that fires before the Brand Manager check.

## Impact

- Low (single candidate per cycle max)
- The For You pool is the only source that surfaces this type of title
- Score 2 is still above the "completely irrelevant" threshold — the candidate gets logged but not auto-applied

## Mitigation

If a Score 2 title contains "Brand Manager" (English) with no obvious FMCG/niche-domain qualifier, up-score to Score 3 during individual review. The same applies to the Cyrillic equivalent "Бренд-менеджер" — that case is already handled by the scorer.

## Verification

Search `score_titles.py` for:
- `"бренд-менеджер"` or `"бренд менеджер"` — should exist (Cyrillic fix)
- `"brand manager"` — if missing, the English fix was never added
- `"beverage"` or `"напитк"` — if present, an FMCG domain demotion exists