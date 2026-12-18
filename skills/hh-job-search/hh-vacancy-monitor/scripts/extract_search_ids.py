#!/usr/bin/env python3
"""
extract_search_ids.py — Extract vacancy IDs+titles from HH.ru search result HTML files.

Usage:
    python3 scripts/extract_search_ids.py <file1.html> [file2.html ...]

Input: one or more HH.ru search result HTML files (downloaded via curl or browser save)
Output: stdout prints per-file counts, writes combined ID|Title mapping to /tmp/all_search_ids.txt

Example:
    curl -s 'https://hh.ru/search/vacancy?...' -o /tmp/hh_ai_p0.html
    curl -s 'https://hh.ru/search/vacancy?...&page=1' -o /tmp/hh_ai_p1.html
    python3 scripts/extract_search_ids.py /tmp/hh_ai_p*.html

Works with both Magritte (data-qa="serp-item__title-text") and legacy HTML formats.
"""
import re, sys, os, html as html_mod, json

OUTPUT_PATH = '/tmp/all_search_ids.txt'


def extract_ids_titles(html_path: str) -> dict[str, str]:
    """Extract vacancy ID -> title pairs from HH.ru search result HTML."""
    with open(html_path, 'r') as f:
        html = f.read()
    pairs: dict[str, str] = {}

    # Primary pattern: serp-item__title-text span
    for m in re.finditer(
        r'vacancy/(\d{6,10})[^"]*"[^>]*>.*?serp-item__title-text[^>]*>([^<]+)<',
        html, re.DOTALL
    ):
        vid = m.group(1)
        title = m.group(2).strip()
        title = title.replace('&amp;', '&').replace('&#x27;', "'").replace('&quot;', '"')
        pairs[vid] = title

    # Fallback 1: JSON-LD structured data (identifier/title pattern — some search pages)
        # Run unconditionally to catch IDs the primary pattern missed
        # (e.g. by_resume pages where only ~20/50 IDs have visible title spans)
        json_ld_count = 0
        for m in re.finditer(
            r'"identifier"\s*:\s*["\']?(\d{6,10})["\']?[^}]*"title"\s*:\s*"([^"]+)"',
            html
        ):
            vid = m.group(1)
            title = m.group(2).replace('\\\\u0026', '&').replace('\\\\/', '/')
            if vid not in pairs:
                pairs[vid] = title
                json_ld_count += 1

        # Fallback 2: by_resume-specific JSON-LD (vacancyId/name keys — different schema)
        # by_resume pages use {"vacancyId":123456,"name":"TITLE"} in data attributes
        # rather than the serp-item__title-text span pattern
        for m in re.finditer(
            r'"vacancyId":(\d{6,10}),"name":"([^"]+)"',
            html
        ):
            vid = m.group(1)
            title = m.group(2).replace('\\u0026', '&').replace('\\u0027', "'").replace('\\/', '/')
            if vid not in pairs:
                pairs[vid] = title
                json_ld_count += 1

        return pairs

    # Safety net: if both Fallback 1 and Fallback 2 are empty (the indented block above
    # only returns when Fallback 2 has a match), return the (possibly empty) pairs dict.
    # Without this, an empty page causes the function to return None → TypeError in main().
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
        pairs = extract_ids_titles(path)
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