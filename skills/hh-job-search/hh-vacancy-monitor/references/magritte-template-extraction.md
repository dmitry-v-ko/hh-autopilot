# Magritte Template Title Extraction

**When to use:** HH.ru search result pages rendered via Magritte UI where `extract_search_ids.py` finds only 1-5 visible titles out of 20+ IDs per page. Proven 2026-07-15: recovered 112 titles from 5 search pages vs 5 by visible-title regex.

**How it works:** Every vacancy's ID and title is present in HTML-escaped JSON inside a large `<template>` tag on the page. The visible titles are deeply nested in Magritte spans that the serp-item regex misses, but the template JSON is complete.

## Extraction code

```python
import re, html as html_mod

def extract_all_titles(files):
    """files: list of path strings (AI p0/p1, II p0/p1, by_resume)"""
    all_pairs = {}
    for fname in files:
        with open(fname, 'r') as f:
            raw = f.read()
        for m in re.finditer(r'<template[^>]*>(.*?)</template>', raw, re.DOTALL):
            content = m.group(1)
            if len(content) < 100000:
                continue  # Only the big page-data template
            decoded = html_mod.unescape(content)
            for m2 in re.finditer(
                r'"vacancyId"\s*:\s*(\d{6,10})\s*,\s*"name"\s*:\s*"([^"]+)"',
                decoded
            ):
                vid = m2.group(1)
                name = m2.group(2).replace('\\u0026', '&').replace('&amp;', '&')
                all_pairs[vid] = name
    return all_pairs
```

## Integration with combine_score.py

```python
pairs = extract_all_titles(['/tmp/hh_ai_p0.html', '/tmp/hh_ai_p1.html',
                             '/tmp/hh_ii_p0.html', '/tmp/hh_ii_p1.html',
                             '/tmp/hh_by_resume.html'])

# Write to pipe-format file for combine_score.py
with open('/tmp/all_titled_ids.txt', 'w') as f:
    for vid in sorted(pairs.keys(), key=int):
        f.write(f'{vid}|{pairs[vid]}\n')

# Then run:
# python3 combine_score.py --sources /tmp/all_titled_ids.txt ...
```

## Output format

`ID|TITLE` (one per line, pipe-separated) — compatible with `combine_score.py --sources`.

## Known edge cases

- IDs found in the template always have titles (unlike JSON-LD which may be absent for individual entrepreneurs)
- The `&#34;` HTML entities in the template decode to `"` via `html.unescape()` — no special handling needed beyond that
- Some titles contain `\u0026` (escaped ampersand) — handle with `.replace('\\u0026', '&')`
- The template tag can be ~600KB — regex is fine but avoid reading the file multiple times
