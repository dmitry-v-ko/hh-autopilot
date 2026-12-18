#!/usr/bin/env python3
"""
Extract company names for target vacancy IDs from saved HH search HTML files.

Usage:
  python3 extract_company_names.py /tmp/target_ids.txt /tmp/hh_*.html

Input format (/tmp/target_ids.txt): one ID per line, e.g.
  132266881
  133829193

Output: prints lines in format ID|CompanyName|VacancyTitle

The script reads inline JSON-LD from the Magritte framework HTML pages.
Each vacancy block contains: "vacancyId":NNN,"name":"TITLE","company":{... "name":"COMPANY"}
"""
import re
import sys

def main():
    if len(sys.argv) < 3:
        print("Usage: extract_company_names.py <target_ids_file> <search_html_file> [search_html_file ...]")
        sys.exit(1)

    # Read target IDs
    target_ids_file = sys.argv[1]
    with open(target_ids_file) as f:
        target_ids = {line.strip() for line in f if line.strip() and line.strip().isdigit()}

    # Read search HTML files
    html_files = sys.argv[2:]
    results = {}

    for fname in html_files:
        try:
            with open(fname) as fh:
                html = fh.read()
        except FileNotFoundError:
            continue

        # Extract from inline JSON: "vacancyId":NNN,"name":"TITLE","company":{... "name":"COMPANY"}
        for m in re.finditer(
            r'"vacancyId":(\d{6,10}),"name":"([^"]*)","company":\{[^}]*"name":"([^"]*)"',
            html
        ):
            vid = m.group(1)
            if vid in target_ids:
                title = m.group(2).replace('\\u0026', '&').replace('&amp;', '&')
                company = m.group(3).replace('\\u0026', '&').replace('&amp;', '&')
                results[vid] = (company, title)

    # Output
    for vid in sorted(target_ids):
        if vid in results:
            company, title = results[vid]
            print(f"{vid}|{company}|{title}")
        else:
            print(f"{vid}|UNKNOWN|UNKNOWN")


if __name__ == "__main__":
    main()