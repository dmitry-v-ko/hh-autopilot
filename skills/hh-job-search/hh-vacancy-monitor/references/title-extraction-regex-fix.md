# Title Extraction: Multi-Strategy Extraction for Magritte HTML

> Confirmed 2026-07-16 10:00 CET. The shipped `extract_search_ids.py` found 4 IDs across 4 search pages; the multi-strategy script found 63.

## Preferred: multi-strategy script

Use the multi-strategy script instead of the shipped `extract_search_ids.py`:

```bash
python3 /data/.hermes/profiles/orchestrator/skills/hh-job-search/hh-vacancy-monitor/scripts/extract_search_ids_multi.py /tmp/hh_*.html
```

This runs 5 strategies in parallel (visible span, JSON-LD, data attributes, template JSON) and captures ALL IDs present in the HTML — even when the Magritte UI hides most from single-regex extraction. Output goes to `/tmp/all_search_ids.txt` in `ID|TITLE|pipe` format, compatible with `combine_score.py`.

## The Problem (single-regex approach)

The shipped `extract_search_ids.py` extracts too few IDs from HH search HTML pages. In this session:
- 4 search pages: hh_ai_p0 (20 IDs by grep), hh_ai_p1 (20), hh_ii_p0 (20), hh_ii_p1 (9)
- Shipped script found: 1, 1, 1, 1 = **3 IDs total**
- Correct regex found: 20, 20, 20, 9 = **59 IDs total**

Root cause: HH.ru uses Magritte UI framework with deeply nested `<span>` elements. The title lives in `<span data-qa="serp-item__title-text">` inside an `<a>` anchor whose href contains the vacancy ID.

## The Working Regex

```python
import re

def extract_ids(html):
    pairs = {}
    for m in re.finditer(
        r'vacancy/(\d{6,10})\?[^"]*"[^>]*>.*?data-qa="serp-item__title-text"[^>]*>([^<]+)<',
        html, re.DOTALL
    ):
        vid = m.group(1)
        title = m.group(2).strip().replace('&amp;', '&')
        pairs[vid] = title
    return pairs
```

Key elements:
- `vacancy/(\d{6,10})\?` — matches the vacancy ID in the href
- `[^"]*` — skips query params inside the href
- `"[^>]*>` — closes the anchor tag's opening
- `.*?data-qa="serp-item__title-text"[^>]*>` — non-greedy match to the title span
- `([^<]+)<` — captures the title text until the next tag
- `re.DOTALL` — required because Magritte renders multi-line HTML

## Standalone Script

```python
#!/usr/bin/env python3
"""Extract ID|TITLE from HH.ru HTML files. Pass all files in one call."""
import re, sys, os

def extract_ids(filepath):
    with open(filepath, 'r', encoding='utf-8') as f:
        html = f.read()
    pairs = {}
    for m in re.finditer(
        r'vacancy/(\d{6,10})\?[^"]*"[^>]*>.*?data-qa="serp-item__title-text"[^>]*>([^<]+)<',
        html, re.DOTALL
    ):
        vid = m.group(1)
        title = m.group(2).strip().replace('&amp;', '&')
        pairs[vid] = title
    filename = os.path.basename(filepath)
    print(f"{filename}: {len(pairs)} IDs")
    return pairs

all_pairs = {}
for f in sys.argv[1:]:
    all_pairs.update(extract_ids(f))

print(f"\nTotal unique: {len(all_pairs)}")

with open('/tmp/all_search_ids.txt', 'w') as out:
    for vid, title in sorted(all_pairs.items()):
        out.write(f"{vid}|{title}\n")
print("Saved to /tmp/all_search_ids.txt")
```

## Fallback When Script Unavailable

```bash
# Bare IDs only (no titles) — quick count/cross-ref
grep -oP 'vacancy/\K\d{6,10}' /tmp/hh_*.html | sort -u
# Count
grep -oP 'vacancy/\K\d{6,10}' /tmp/hh_*.html | sort -u | wc -l
```

The grep-based fallback never crashes but produces bare IDs — combine_score.py needs pipe-separated `ID|TITLE` format. Use it for quick counting or cross-reference only.

## Historical Context

Before 2026-07, `extract_search_ids.py` used a different regex that worked because HH.ru used an older HTML format. The Magritte migration (~June 2026) nested the title span deeper inside the anchor tag. The shipped script's old regex (`serp-item__title-text` within the anchor context but without the `re.DOTALL` flag or with a different anchor structure) now produces 1-3 hits per page.

The skill's SKILL.md references `references/magritte-template-extraction.md` for template-based extraction — that file exists on disk and documents the `<template>` tag JSON approach. The multi-strategy script (`extract_search_ids_multi.py`) combines both approaches (strategy 5 = template JSON) in a single command.

## Verify File Counts

After extraction, verify against grep-based counts to ensure you got all IDs:
```bash
grep -oP 'vacancy/\K\d{6,10}' /tmp/hh_ai_p0.html | sort -u | wc -l
# Should match "hh_ai_p0.html: 20 IDs" output from script
```
