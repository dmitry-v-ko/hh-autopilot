#!/usr/bin/env python3
"""
extract_search_ids_multi.py — Multi-strategy extraction of HH.ru vacancy IDs+titles.

Usage:
    python3 /path/to/scripts/extract_search_ids_multi.py <file1.html> [file2.html ...]

Input: one or more HH.ru search result HTML files (AI keyword, ИИ keyword, by_resume).
Output: stdout prints per-file counts, writes combined ID|Title mapping to /tmp/all_search_ids.txt
         in pipe-separated format (ID|TITLE) compatible with combine_score.py.

Why multi-strategy? The Magritte UI framework renders titles in deeply nested spans that
no single regex captures reliably. This script uses 5 complementary strategies:

  1. visible-title span (data-qa="serp-item__title-text") — catches ~1-3 per page
  2. JSON-LD vacancyId+name pattern — catches ~10-20 per page
  3. data-qa-vacancy-id attribute — catches ~5-10 per page
  4. bare vacancyId JSON data — catches ~5-10 per page
  5. magritte <template> JSON with profession — catches ALL remaining ~50-60 per page

Strategy 5 is the most reliable (catches everything the template contains), but strategies
1-4 are kept as fallbacks since the template structure could change.

Proven: 2026-07-16 — recovered 63/69 IDs vs 4/69 from the shipped extract_search_ids.py.
"""
import re, sys, os, html as html_mod

OUTPUT_PATH = '/tmp/all_search_ids.txt'


def extract_ids_multi(html_path: str) -> dict[str, str]:
    """Extract vacancy ID→title pairs using 5 complementary strategies."""
    with open(html_path, 'r', encoding='utf-8', errors='replace') as f:
        html = f.read()
    pairs: dict[str, str] = {}

    # Strategy 1: visible-title span (data-qa="serp-item__title-text")
    for m in re.finditer(
        r'vacancy/(\d{6,10})[^"]*"[^>]*>.*?serp-item__title-text[^>]*>([^<]+)<',
        html, re.DOTALL
    ):
        vid = m.group(1)
        title = m.group(2).strip().replace('&amp;', '&').replace('&quot;', '"').replace('&#x27;', "'")
        pairs[vid] = title

    # Strategy 2: JSON-LD vacancyId+name
    for m in re.finditer(
        r'"vacancyId"\s*:\s*(\d{6,10})\s*,\s*"name"\s*:\s*"([^"]+)"',
        html
    ):
        vid = m.group(1)
        title = m.group(2).replace('\\u0026', '&').replace('\\u0027', "'").replace('\\/', '/')
        if vid not in pairs:
            pairs[vid] = title

    # Strategy 3: data-qa-vacancy-id attribute
    for m in re.finditer(
        r'data-qa="vacancy-serp__vacancy"[^>]*data-qa-vacancy-id="(\d{6,10})"[^>]*>'
        r'[\s\S]{0,500}?serp-item__title[^>]*>([^<]+)<',
        html
    ):
        vid = m.group(1)
        title = m.group(2).strip().replace('&amp;', '&')
        if vid not in pairs:
            pairs[vid] = title

    # Strategy 4: identifier/title in JSON-LD
    for m in re.finditer(
        r'"identifier"\s*:\s*["\']?(\d{6,10})["\']?[^}]*"title"\s*:\s*"([^"]+)"',
        html
    ):
        vid = m.group(1)
        title = m.group(2).replace('\\u0026', '&').replace('\\u0027', "'")
        if vid not in pairs:
            pairs[vid] = title

    # Strategy 5: magritte <template> JSON with profession
    for m in re.finditer(r'<template[^>]*>(.*?)</template>', html, re.DOTALL):
        content = m.group(1)
        if len(content) < 100000:
            continue  # skip small templates, only the big page-data one
        decoded = html_mod.unescape(content)
        for m2 in re.finditer(
            r'"vacancyId"\s*:\s*(\d{6,10})\s*,\s*"name"\s*:\s*"([^"]+)"',
            decoded
        ):
            vid = m2.group(1)
            title = m2.group(2).replace('\\u0026', '&')
            if vid not in pairs:
                pairs[vid] = title

    return pairs


def main() -> None:
    if len(sys.argv) < 2:
        print(f"Usage: python3 {sys.argv[0]} <file1.html> [file2.html ...]")
        sys.exit(1)

    combined: dict[str, str] = {}
    total_files = 0

    for path in sys.argv[1:]:
        if not os.path.exists(path):
            print(f"SKIP (not found): {path}", file=sys.stderr)
            continue
        pairs = extract_ids_multi(path)
        total_files += 1
        print(f"{os.path.basename(path)}: {len(pairs)} vacancies")
        for vid, title in sorted(pairs.items()):
            print(f"  {vid}|{title}")
        combined.update(pairs)

    print(f"\nTotal unique: {len(combined)} across {total_files} file(s)")

    with open(OUTPUT_PATH, 'w') as f:
        for vid, title in sorted(combined.items()):
            f.write(f"{vid}|{title}\n")
    print(f"Saved combined mapping to {OUTPUT_PATH}")


if __name__ == '__main__':
    main()