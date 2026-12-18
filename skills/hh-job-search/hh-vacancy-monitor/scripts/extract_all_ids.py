#!/usr/bin/env python3
"""
extract_all_ids.py — Comprehensive vacancy ID+title extraction from HH.ru search HTML.

Extracts from ALL data sources in this priority (merges results):
  1. <template> tag JSON (Magritte) — most complete, catches all IDs
  2. JSON-LD (application/ld+json) — schema.org JobPosting
  3. data-vacancy-id attributes + by_resume JSON patterns
  4. Visible serp-item__title-text spans (fast, ~1-5 IDs/page in Magritte mode)

Usage:
    python3 scripts/extract_all_ids.py /tmp/hh_ai_p0.html [/tmp/hh_ai_p1.html ...]

Input: one or more HH.ru search result HTML files (curl-downloaded via fetch_search_pages.py)
Output: stdout prints per-file counts, writes combined ID|Title mapping to /tmp/all_search_ids.txt

When to use:
  - The shipped extract_search_ids.py finds only ~1-5 visible titles per page
    (Magritte template mode — HH.ru stores all data in <template> JSON)
  - You need the full set of IDs (20-50 per page) for cross-referencing
  - Proven 2026-07-15: recovered 59 IDs from 4 pages vs 4 by visible-title regex

Integration with combine_score.py:
    python3 scripts/extract_all_ids.py /tmp/hh_*.html
    python3 scripts/combine_score.py --sources /tmp/all_search_ids.txt ...
"""
import re, sys, os, html as html_mod, json

OUTPUT_PATH = '/tmp/all_search_ids.txt'


def extract_all(html_path: str) -> dict[str, str]:
    """
    Run ALL extraction methods on one HTML file, merge by best title.
    Order of precedence for titles: template > jsonld > data-attr > visible.
    """
    with open(html_path, 'r') as f:
        html = f.read()

    pairs: dict[str, str] = {}

    # 1. <template> tag JSON (Magritte) — most complete
    for m in re.finditer(r'<template[^>]*>(.*?)</template>', html, re.DOTALL):
        content = m.group(1)
        if len(content) < 100000:
            continue
        decoded = html_mod.unescape(content)
        for m2 in re.finditer(
            r'"vacancyId"\s*:\s*(\d{6,10})\s*,\s*"name"\s*:\s*"([^"]+)"',
            decoded
        ):
            vid = m2.group(1)
            name = m2.group(2).replace('\\u0026', '&').replace('&amp;', '&')
            if vid not in pairs:
                pairs[vid] = name

    # 2. JSON-LD (application/ld+json) script tags
    for m in re.finditer(
        r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>',
        html, re.DOTALL
    ):
        try:
            data = json.loads(m.group(1))
            entries = data if isinstance(data, list) else [data]
            for entry in entries:
                if isinstance(entry, dict) and entry.get('@type') == 'JobPosting':
                    url = entry.get('url', '')
                    id_m = re.search(r'/vacancy/(\d+)', url)
                    title = entry.get('title', '')
                    if id_m and title and id_m.group(1) not in pairs:
                        pairs[id_m.group(1)] = title.replace('&amp;', '&')
        except (json.JSONDecodeError, AttributeError):
            pass

    # 3. data-vacancy-id attributes + by_resume JSON patterns
    for m in re.finditer(
        r'data-qa="vacancy-serp__vacancy[^"]*"[^>]*data-vacancy-id="(\d+)"',
        html
    ):
        vid = m.group(1)
        if vid not in pairs:
            pairs[vid] = pairs.get(vid, '')

    for m in re.finditer(
        r'"vacancyId"\s*:\s*(\d{6,10})\s*,\s*"name"\s*:\s*"([^"]+)"',
        html
    ):
        vid = m.group(1)
        title = m.group(2).replace('\\u0026', '&').replace('\\u0027', "'")
        if vid not in pairs:
            pairs[vid] = title
        elif not pairs[vid] and title:
            pairs[vid] = title

    for m in re.finditer(
        r'"identifier"\s*:\s*"?(\d{6,10})"?[^}]*"title"\s*:\s*"([^"]+)"',
        html
    ):
        vid = m.group(1)
        title = m.group(2).replace('\\\\u0026', '&').replace('\\\\/', '/')
        if vid not in pairs:
            pairs[vid] = title
        elif not pairs[vid] and title:
            pairs[vid] = title

    # 4. Visible serp-item__title-text spans
    for m in re.finditer(
        r'vacancy/(\d{6,10})[^"]*"[^>]*>.*?serp-item__title-text[^>]*>([^<]+)<',
        html, re.DOTALL
    ):
        vid = m.group(1)
        title = m.group(2).strip()
        title = title.replace('&amp;', '&').replace('&#x27;', "'").replace('&quot;', '"')
        if vid not in pairs:
            pairs[vid] = title
        elif not pairs[vid] and title:
            pairs[vid] = title

    return pairs


def main() -> None:
    if len(sys.argv) < 2:
        print(f'Usage: python3 {sys.argv[0]} <file1.html> [file2.html ...]')
        sys.exit(1)

    combined: dict[str, str] = {}
    for path in sys.argv[1:]:
        if not os.path.exists(path):
            print(f'SKIP (not found): {path}', file=sys.stderr)
            continue
        pairs = extract_all(path)
        print(f'{os.path.basename(path)}: {len(pairs)} vacancies')
        combined.update(pairs)

    print(f'\nTotal unique: {len(combined)} across {len(sys.argv) - 1} file(s)')

    with open(OUTPUT_PATH, 'w') as f:
        for vid, title in sorted(combined.items()):
            f.write(f'{vid}|{title}\n')
    print(f'Saved combined mapping to {OUTPUT_PATH}')


if __name__ == '__main__':
    main()